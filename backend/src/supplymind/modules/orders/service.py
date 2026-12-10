"""Order recording, receipts, and transparent vendor delivery performance."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.errors import AppError
from supplymind.core.ids import new_id
from supplymind.core.pagination import Page
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import OrderStatus, StockReason
from supplymind.modules.audit.repository import AuditRepository
from supplymind.modules.catalog.repository import CatalogRepository
from supplymind.modules.catalog.values import quantity
from supplymind.modules.inventory.service import InventoryService
from supplymind.modules.orders.models import Order, OrderLine
from supplymind.modules.orders.repository import OrderRepository
from supplymind.modules.orders.schemas import (
    OrderCreate,
    OrderLineView,
    OrderReceiptRequest,
    OrderView,
    VendorDeliveryObservation,
    VendorDeliveryPerformance,
)
from supplymind.modules.risk.triggers import schedule_product_risk_recalc

_NOT_FOUND = AppError("not_found", "Resource not found.", status_code=404)
_MIN_RELIABILITY_N = 5


class OrderService:
    def __init__(
        self,
        session: Session,
        tenant: TenantContext,
        *,
        actor_id: UUID,
        request_id: str | None,
        clock: Clock,
        settings: Settings,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._repo = OrderRepository(session, tenant)
        self._catalog = CatalogRepository(session, tenant)
        self._audit = AuditRepository(session)
        self._inventory = InventoryService(
            session,
            tenant,
            actor_id=actor_id,
            request_id=request_id,
        )
        self._actor_id = actor_id
        self._request_id = request_id
        self._clock = clock
        self._settings = settings

    def _schedule_lines(self, product_ids: list[UUID]) -> None:
        for product_id in product_ids:
            schedule_product_risk_recalc(
                self._session,
                self._tenant,
                product_id,
                clock=self._clock,
                settings=self._settings,
                request_id=self._request_id,
            )

    def create(self, body: OrderCreate) -> OrderView:
        if body.expected_date < body.order_date:
            raise AppError(
                "validation_error",
                "Request validation failed",
                status_code=422,
                details={"field": "expected_date", "reason": "before_order_date"},
            )
        vendor = self._catalog.get_vendor(body.vendor_id, include_archived=False)
        if vendor is None:
            raise _NOT_FOUND
        product_ids: set[UUID] = set()
        lines: list[tuple[UUID, Decimal]] = []
        for item in body.lines:
            if item.product_id in product_ids:
                raise AppError(
                    "validation_error",
                    "Request validation failed",
                    status_code=422,
                    details={"field": "lines", "reason": "duplicate_product"},
                )
            product_ids.add(item.product_id)
            product = self._catalog.get_product(item.product_id, include_archived=False)
            if product is None:
                raise _NOT_FOUND
            try:
                qty = quantity(item.qty_ordered)
            except ValueError as exc:
                raise AppError(
                    "validation_error",
                    "Request validation failed",
                    status_code=422,
                    details={"field": "qty_ordered"},
                ) from exc
            if qty <= 0:
                raise AppError(
                    "validation_error",
                    "Request validation failed",
                    status_code=422,
                    details={"field": "qty_ordered", "reason": "must_be_positive"},
                )
            lines.append((item.product_id, qty))

        order = Order(
            id=new_id(),
            vendor_id=body.vendor_id,
            order_date=body.order_date,
            expected_date=body.expected_date,
            actual_delivery_date=None,
            status=OrderStatus.OPEN,
        )
        try:
            self._repo.add_order(order)
            self._session.flush()
            for product_id, qty in lines:
                self._repo.add_line(
                    OrderLine(
                        id=new_id(),
                        order_id=order.id,
                        product_id=product_id,
                        qty_ordered=qty,
                        qty_received=Decimal("0"),
                    )
                )
            self._audit.append(
                workspace_id=self._tenant.workspace_id,
                actor=str(self._actor_id),
                action="order_created",
                entity_type="order",
                entity_id=order.id,
                before=None,
                after={
                    "vendor_id": str(body.vendor_id),
                    "order_date": body.order_date.isoformat(),
                    "expected_date": body.expected_date.isoformat(),
                    "line_count": len(lines),
                },
                request_id=self._request_id,
            )
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            raise AppError(
                "order_conflict",
                "The order could not be saved.",
                status_code=409,
            ) from None
        except Exception:
            self._session.rollback()
            raise
        self._schedule_lines([product_id for product_id, _qty in lines])
        return self.get(order.id)

    def get(self, order_id: UUID) -> OrderView:
        order = self._repo.get_order(order_id)
        if order is None:
            raise _NOT_FOUND
        return _order_view(order, self._repo.list_lines(order.id), today=self._clock.now().date())

    def list(
        self,
        *,
        page: int,
        page_size: int,
        vendor_id: UUID | None,
        status: OrderStatus | None,
    ) -> Page[OrderView]:
        if vendor_id is not None and self._catalog.get_vendor(vendor_id) is None:
            raise _NOT_FOUND
        rows, total = self._repo.list_orders(
            page=page,
            page_size=page_size,
            vendor_id=vendor_id,
            status=status,
        )
        today = self._clock.now().date()
        items = [_order_view(order, self._repo.list_lines(order.id), today=today) for order in rows]
        return Page(items=items, page=page, page_size=page_size, total=total)

    def receive(self, order_id: UUID, body: OrderReceiptRequest) -> OrderView:
        order = self._repo.get_order(order_id, for_update=True)
        if order is None:
            raise _NOT_FOUND
        if order.status != OrderStatus.OPEN:
            raise AppError(
                "order_not_open",
                "Only open orders can receive stock.",
                status_code=409,
                details={"status": order.status.value},
            )
        try:
            for item in body.lines:
                try:
                    qty = quantity(item.qty)
                except ValueError as exc:
                    raise AppError(
                        "validation_error",
                        "Request validation failed",
                        status_code=422,
                        details={"field": "qty"},
                    ) from exc
                if qty <= 0:
                    raise AppError(
                        "validation_error",
                        "Request validation failed",
                        status_code=422,
                        details={"field": "qty", "reason": "must_be_positive"},
                    )
                line = self._repo.get_line_for_update(order.id, item.product_id)
                if line is None:
                    raise _NOT_FOUND
                remaining = line.qty_ordered - line.qty_received
                if qty > remaining:
                    raise AppError(
                        "receipt_exceeds_ordered",
                        "Receipt quantity exceeds the outstanding ordered quantity.",
                        status_code=409,
                        details={
                            "product_id": str(item.product_id),
                            "outstanding": str(remaining),
                        },
                    )
                line.qty_received = line.qty_received + qty
                self._inventory.apply_delta_uncommitted(
                    item.product_id,
                    delta=qty,
                    reason=StockReason.RECEIPT,
                    note="Order receipt",
                    source_ref=f"order_receipt:{order.id}:{line.id}:{new_id()}",
                )

            lines = self._repo.list_lines(order.id)
            fully_received = all(line.qty_received == line.qty_ordered for line in lines)
            if body.complete or fully_received:
                if not fully_received:
                    raise AppError(
                        "order_incomplete",
                        "Cannot mark the order delivered while quantities remain outstanding.",
                        status_code=409,
                    )
                delivery_date = body.actual_delivery_date or self._clock.now().date()
                order.actual_delivery_date = delivery_date
                order.status = OrderStatus.DELIVERED
            elif body.actual_delivery_date is not None:
                raise AppError(
                    "validation_error",
                    "Request validation failed",
                    status_code=422,
                    details={
                        "field": "actual_delivery_date",
                        "reason": "only_when_completing",
                    },
                )

            self._audit.append(
                workspace_id=self._tenant.workspace_id,
                actor=str(self._actor_id),
                action="order_receipt_recorded",
                entity_type="order",
                entity_id=order.id,
                before={"status": OrderStatus.OPEN.value},
                after={
                    "status": order.status.value,
                    "actual_delivery_date": (
                        order.actual_delivery_date.isoformat()
                        if order.actual_delivery_date
                        else None
                    ),
                    "receipt_lines": len(body.lines),
                },
                request_id=self._request_id,
            )
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            raise AppError(
                "order_conflict",
                "The receipt could not be saved.",
                status_code=409,
            ) from None
        except Exception:
            self._session.rollback()
            raise
        self._schedule_lines([item.product_id for item in body.lines])
        return self.get(order.id)

    def cancel(self, order_id: UUID) -> OrderView:
        order = self._repo.get_order(order_id, for_update=True)
        if order is None:
            raise _NOT_FOUND
        if order.status != OrderStatus.OPEN:
            raise AppError(
                "order_not_open",
                "Only open orders can be cancelled.",
                status_code=409,
                details={"status": order.status.value},
            )
        lines = self._repo.list_lines(order.id)
        if any(line.qty_received > 0 for line in lines):
            raise AppError(
                "order_has_receipts",
                "Orders with recorded receipts cannot be cancelled.",
                status_code=409,
            )
        previous = order.status.value
        order.status = OrderStatus.CANCELLED
        order.actual_delivery_date = None
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=str(self._actor_id),
            action="order_cancelled",
            entity_type="order",
            entity_id=order.id,
            before={"status": previous},
            after={"status": OrderStatus.CANCELLED.value},
            request_id=self._request_id,
        )
        product_ids = [line.product_id for line in lines]
        self._session.commit()
        self._schedule_lines(product_ids)
        return self.get(order.id)

    def vendor_delivery_performance(self, vendor_id: UUID) -> VendorDeliveryPerformance:
        vendor = self._catalog.get_vendor(vendor_id)
        if vendor is None:
            raise _NOT_FOUND
        delivered = self._repo.list_delivered_for_vendor(vendor_id)
        observations: list[VendorDeliveryObservation] = []
        lead_sum = 0
        late_sum = 0
        on_time = 0
        for order in delivered:
            actual = order.actual_delivery_date
            if actual is None:
                continue
            lead = (actual - order.order_date).days
            lateness = (actual - order.expected_date).days
            is_on_time = lateness <= 0
            if is_on_time:
                on_time += 1
            lead_sum += lead
            late_sum += lateness
            observations.append(
                VendorDeliveryObservation(
                    order_id=order.id,
                    order_date=order.order_date,
                    expected_date=order.expected_date,
                    actual_delivery_date=actual,
                    lead_time_days=lead,
                    lateness_days=lateness,
                    on_time=is_on_time,
                )
            )
        count = len(observations)
        if count == 0:
            return VendorDeliveryPerformance(
                vendor_id=vendor_id,
                delivered_order_count=0,
                on_time_count=0,
                late_count=0,
                mean_lead_time_days=None,
                mean_lateness_days=None,
                on_time_rate=None,
                evidence_status="insufficient",
                observations=[],
            )
        mean_lead = (Decimal(lead_sum) / Decimal(count)).quantize(Decimal("0.001"))
        mean_late = (Decimal(late_sum) / Decimal(count)).quantize(Decimal("0.001"))
        rate = (Decimal(on_time) / Decimal(count)).quantize(Decimal("0.0001"))
        evidence = "sufficient" if count >= _MIN_RELIABILITY_N else "insufficient"
        return VendorDeliveryPerformance(
            vendor_id=vendor_id,
            delivered_order_count=count,
            on_time_count=on_time,
            late_count=count - on_time,
            mean_lead_time_days=mean_lead,
            mean_lateness_days=mean_late,
            on_time_rate=rate,
            evidence_status=evidence,
            observations=observations,
        )


def _order_view(order: Order, lines: list[OrderLine], *, today: date) -> OrderView:
    is_late = False
    if order.status == OrderStatus.DELIVERED and order.actual_delivery_date is not None:
        is_late = order.actual_delivery_date > order.expected_date
    elif order.status == OrderStatus.OPEN:
        is_late = today > order.expected_date
    return OrderView(
        id=order.id,
        vendor_id=order.vendor_id,
        order_date=order.order_date,
        expected_date=order.expected_date,
        actual_delivery_date=order.actual_delivery_date,
        status=order.status,
        is_late=is_late,
        lines=[
            OrderLineView(
                id=line.id,
                product_id=line.product_id,
                qty_ordered=line.qty_ordered,
                qty_received=line.qty_received,
                qty_outstanding=line.qty_ordered - line.qty_received,
            )
            for line in lines
        ],
        created_at=order.created_at,
    )
