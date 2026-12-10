"""Load RiskInputs from the database for one product."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import OrderStatus, VendorRole
from supplymind.modules.catalog.repository import CatalogRepository
from supplymind.modules.inventory.repository import InventoryRepository
from supplymind.modules.orders.models import Order, OrderLine
from supplymind.modules.orders.repository import OrderRepository
from supplymind.modules.risk.constants import LOOKBACK_DAYS, SEASONALITY_HISTORY_DAYS
from supplymind.modules.risk.types import (
    CoverageWindow,
    DailySalePoint,
    DeliveredOrderObservation,
    FxDelayInput,
    FxDepreciationSnapshot,
    OpenOrderObservation,
    RiskInputs,
)
from supplymind.modules.sales.models import SalesDaily
from supplymind.modules.sales.repository import SalesRepository
from supplymind.modules.signals.fx_beta import estimate_fx_beta
from supplymind.modules.signals.fx_depreciation import compute_depreciation_30d, fx_arrival_delay
from supplymind.modules.signals.fx_repository import FxRepository
from supplymind.modules.signals.fx_service import DEFAULT_RATE_TYPE
from supplymind.modules.workspaces.models import WorkspaceSettings


def load_risk_inputs(
    session: Session,
    tenant: TenantContext,
    product_id: UUID,
    *,
    as_of: date,
    now: datetime | None = None,
    staleness_hours: int = 48,
) -> RiskInputs | None:
    from datetime import UTC, datetime

    clock_now = now if now is not None else datetime.now(tz=UTC)
    catalog = CatalogRepository(session, tenant)
    product = catalog.get_product(product_id, include_archived=False)
    if product is None:
        return None

    sales_repo = SalesRepository(session, tenant)
    coverage_row = sales_repo.get_coverage(product_id)
    coverage = (
        None
        if coverage_row is None
        else CoverageWindow(
            covered_from=coverage_row.covered_from,
            covered_to=coverage_row.covered_to,
        )
    )

    window_start = as_of - timedelta(days=LOOKBACK_DAYS - 1)
    seasonality_start = as_of - timedelta(days=SEASONALITY_HISTORY_DAYS)
    sale_rows = list(
        session.scalars(
            select(SalesDaily).where(
                SalesDaily.workspace_id == tenant.workspace_id,
                SalesDaily.product_id == product_id,
                SalesDaily.sale_date >= seasonality_start,
                SalesDaily.sale_date <= as_of,
            )
        )
    )
    all_sales = tuple(DailySalePoint(day=row.sale_date, quantity=row.quantity) for row in sale_rows)
    sales = tuple(point for point in all_sales if point.day >= window_start)

    link = catalog.get_link(product_id, VendorRole.PRIMARY)
    vendor = catalog.get_vendor(link.vendor_id) if link is not None else None
    orders_repo = OrderRepository(session, tenant)
    delivered: tuple[DeliveredOrderObservation, ...] = ()
    imports_goods = False
    if vendor is not None:
        imports_goods = bool(vendor.imports_goods)
        delivered = tuple(
            DeliveredOrderObservation(
                order_date=order.order_date,
                expected_date=order.expected_date,
                actual_delivery_date=order.actual_delivery_date,
            )
            for order in orders_repo.list_delivered_for_vendor(vendor.id)
            if order.actual_delivery_date is not None
        )

    open_orders = _open_orders_for_product(session, tenant.workspace_id, product_id)

    inventory = InventoryRepository(session, tenant)
    latest_adj = inventory.latest_for_product(product_id)

    settings = session.scalar(
        select(WorkspaceSettings).where(WorkspaceSettings.workspace_id == tenant.workspace_id)
    )
    thresholds = {
        "medium": 0.25,
        "high": 0.50,
        "critical": 0.80,
    }
    enabled: tuple[str, ...] = ()
    configured_beta: Decimal | None = None
    preferred_rate_type = DEFAULT_RATE_TYPE
    if settings is not None:
        raw = settings.alert_thresholds
        for key in ("medium", "high", "critical"):
            value = raw.get(key)
            if isinstance(value, (int, float, Decimal)):
                thresholds[key] = float(value)
        enabled = tuple(str(item) for item in settings.enabled_risk_factors)
        configured_beta = settings.fx_delay_beta
        if settings.fx_rate_type:
            preferred_rate_type = settings.fx_rate_type

    fx_delay = _load_fx_delay(
        session,
        as_of=as_of,
        imports_goods=imports_goods,
        delivered=delivered,
        configured_beta=configured_beta,
        rate_type=preferred_rate_type,
        staleness_hours=staleness_hours,
        now=clock_now,
    )

    return RiskInputs(
        product_id=product.id,
        workspace_id=tenant.workspace_id,
        as_of=as_of,
        stock=product.current_stock,
        reorder_threshold=product.reorder_threshold,
        sales=sales,
        coverage=coverage,
        primary_vendor_id=None if vendor is None else vendor.id,
        typical_lead_time_days=None if vendor is None else vendor.typical_lead_time_days,
        delivered_orders=delivered,
        open_orders=open_orders,
        last_stock_adjustment_at=None if latest_adj is None else latest_adj.created_at,
        alert_thresholds=thresholds,
        enabled_risk_factors=enabled,
        imports_goods=imports_goods,
        seasonality_sales=all_sales,
        fx_delay=fx_delay,
        seasonality_multiplier=1.0,
    )


def _load_fx_delay(
    session: Session,
    *,
    as_of: date,
    imports_goods: bool,
    delivered: tuple[DeliveredOrderObservation, ...],
    configured_beta: Decimal | None,
    rate_type: str,
    staleness_hours: int,
    now: datetime,
) -> FxDelayInput:
    repo = FxRepository(session)
    depreciation = compute_depreciation_30d(
        repo,
        as_of=as_of,
        rate_type=rate_type,
        now=now,
        staleness_hours=staleness_hours,
    )
    beta_result = estimate_fx_beta(
        repo=repo,
        delivered_import_orders=delivered if imports_goods else (),
        rate_type=rate_type,
        configured_beta=configured_beta,
    )
    delay = fx_arrival_delay(
        imports_goods=imports_goods,
        depreciation=depreciation,
        beta=beta_result.beta,
        beta_tier=beta_result.evidence_tier,
    )
    dep_snap = None
    if delay.depreciation is not None:
        dep_snap = FxDepreciationSnapshot(
            delta_30=delay.depreciation.delta_30,
            rate_type=delay.depreciation.rate_type,
            stale=delay.depreciation.stale,
            reason=delay.depreciation.reason,
        )
    return FxDelayInput(
        delta_fx_days=delay.delta_fx_days,
        beta=delay.beta,
        beta_tier=delay.beta_tier,
        included=delay.included,
        reason=delay.reason,
        depreciation=dep_snap,
    )


def _open_orders_for_product(
    session: Session,
    workspace_id: UUID,
    product_id: UUID,
) -> tuple[OpenOrderObservation, ...]:
    rows = session.execute(
        select(Order.expected_date, OrderLine.qty_ordered, OrderLine.qty_received)
        .join(OrderLine, OrderLine.order_id == Order.id)
        .where(
            Order.workspace_id == workspace_id,
            OrderLine.workspace_id == workspace_id,
            OrderLine.product_id == product_id,
            Order.status == OrderStatus.OPEN,
        )
    ).all()
    observations: list[OpenOrderObservation] = []
    for expected_date, qty_ordered, qty_received in rows:
        outstanding = qty_ordered - qty_received
        if outstanding > 0:
            observations.append(
                OpenOrderObservation(
                    expected_date=expected_date,
                    qty_outstanding=outstanding,
                )
            )
    return tuple(observations)
