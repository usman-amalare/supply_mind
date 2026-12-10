"""Tenant-scoped alert persistence."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import AlertStatus, AlertType
from supplymind.db.repository import TenantRepository
from supplymind.modules.alerts.models import Alert
from supplymind.modules.alerts.thresholds import dedupe_key


class AlertRepository(TenantRepository):
    def __init__(self, session: Session, tenant: TenantContext) -> None:
        super().__init__(session, tenant)

    def add(self, row: Alert) -> Alert:
        row.workspace_id = self.workspace_id
        self._session.add(row)
        return row

    def get(self, alert_id: UUID) -> Alert | None:
        return self._session.scalar(
            select(Alert).where(
                Alert.workspace_id == self.workspace_id,
                Alert.id == alert_id,
            )
        )

    def get_active(self, product_id: UUID, alert_type: AlertType) -> Alert | None:
        key = dedupe_key(product_id, alert_type.value)
        return self._session.scalar(
            select(Alert).where(
                Alert.workspace_id == self.workspace_id,
                Alert.dedupe_key == key,
                Alert.status.in_((AlertStatus.OPEN, AlertStatus.ACKNOWLEDGED)),
            )
        )

    def list_alerts(
        self,
        *,
        page: int,
        page_size: int,
        status: AlertStatus | None = None,
        product_id: UUID | None = None,
        alert_type: AlertType | None = None,
    ) -> tuple[list[Alert], int]:
        filters = [Alert.workspace_id == self.workspace_id]
        if status is not None:
            filters.append(Alert.status == status)
        if product_id is not None:
            filters.append(Alert.product_id == product_id)
        if alert_type is not None:
            filters.append(Alert.alert_type == alert_type)
        total = int(
            self._session.scalar(select(func.count()).select_from(Alert).where(*filters)) or 0
        )
        rows = list(
            self._session.scalars(
                select(Alert)
                .where(*filters)
                .order_by(Alert.opened_at.desc(), Alert.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total
