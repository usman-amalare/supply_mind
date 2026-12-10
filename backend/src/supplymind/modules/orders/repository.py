"""Tenant-scoped order persistence."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import OrderStatus
from supplymind.db.repository import TenantRepository
from supplymind.modules.orders.models import Order, OrderLine


class OrderRepository(TenantRepository):
    def __init__(self, session: Session, tenant: TenantContext) -> None:
        super().__init__(session, tenant)

    def add_order(self, order: Order) -> Order:
        order.workspace_id = self.workspace_id
        self._session.add(order)
        return order

    def add_line(self, line: OrderLine) -> OrderLine:
        line.workspace_id = self.workspace_id
        self._session.add(line)
        return line

    def get_order(self, order_id: UUID, *, for_update: bool = False) -> Order | None:
        statement = select(Order).where(
            Order.workspace_id == self.workspace_id,
            Order.id == order_id,
        )
        if for_update:
            statement = statement.with_for_update()
        return self._session.scalar(statement)

    def list_lines(self, order_id: UUID) -> list[OrderLine]:
        return list(
            self._session.scalars(
                select(OrderLine)
                .where(
                    OrderLine.workspace_id == self.workspace_id,
                    OrderLine.order_id == order_id,
                )
                .order_by(OrderLine.id.asc())
            )
        )

    def get_line_for_update(self, order_id: UUID, product_id: UUID) -> OrderLine | None:
        return self._session.scalar(
            select(OrderLine)
            .where(
                OrderLine.workspace_id == self.workspace_id,
                OrderLine.order_id == order_id,
                OrderLine.product_id == product_id,
            )
            .with_for_update()
        )

    def list_orders(
        self,
        *,
        page: int,
        page_size: int,
        vendor_id: UUID | None,
        status: OrderStatus | None,
    ) -> tuple[list[Order], int]:
        filters = [Order.workspace_id == self.workspace_id]
        if vendor_id is not None:
            filters.append(Order.vendor_id == vendor_id)
        if status is not None:
            filters.append(Order.status == status)
        total = int(
            self._session.scalar(select(func.count()).select_from(Order).where(*filters)) or 0
        )
        rows = list(
            self._session.scalars(
                select(Order)
                .where(*filters)
                .order_by(Order.order_date.desc(), Order.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total

    def list_delivered_for_vendor(self, vendor_id: UUID) -> list[Order]:
        return list(
            self._session.scalars(
                select(Order)
                .where(
                    Order.workspace_id == self.workspace_id,
                    Order.vendor_id == vendor_id,
                    Order.status == OrderStatus.DELIVERED,
                )
                .order_by(Order.actual_delivery_date.asc(), Order.id.asc())
            )
        )
