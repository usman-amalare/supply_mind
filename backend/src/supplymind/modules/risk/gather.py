"""Load RiskInputs from the database for one product."""

from __future__ import annotations

from datetime import date, timedelta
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
from supplymind.modules.risk.constants import LOOKBACK_DAYS
from supplymind.modules.risk.types import (
    CoverageWindow,
    DailySalePoint,
    DeliveredOrderObservation,
    OpenOrderObservation,
    RiskInputs,
)
from supplymind.modules.sales.models import SalesDaily
from supplymind.modules.sales.repository import SalesRepository
from supplymind.modules.workspaces.models import WorkspaceSettings


def load_risk_inputs(
    session: Session,
    tenant: TenantContext,
    product_id: UUID,
    *,
    as_of: date,
) -> RiskInputs | None:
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
    sale_rows = list(
        session.scalars(
            select(SalesDaily).where(
                SalesDaily.workspace_id == tenant.workspace_id,
                SalesDaily.product_id == product_id,
                SalesDaily.sale_date >= window_start,
                SalesDaily.sale_date <= as_of,
            )
        )
    )
    sales = tuple(DailySalePoint(day=row.sale_date, quantity=row.quantity) for row in sale_rows)

    link = catalog.get_link(product_id, VendorRole.PRIMARY)
    vendor = catalog.get_vendor(link.vendor_id) if link is not None else None
    orders_repo = OrderRepository(session, tenant)
    delivered: tuple[DeliveredOrderObservation, ...] = ()
    if vendor is not None:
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
    if settings is not None:
        raw = settings.alert_thresholds
        for key in ("medium", "high", "critical"):
            value = raw.get(key)
            if isinstance(value, (int, float, Decimal)):
                thresholds[key] = float(value)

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
        seasonality_multiplier=1.0,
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
