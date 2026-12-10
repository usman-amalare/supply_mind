"""Tenant-scoped notification persistence (records only; no SMTP in Stage 11)."""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from supplymind.core.tenancy import TenantContext
from supplymind.db.repository import TenantRepository
from supplymind.modules.alerts.models import Alert
from supplymind.modules.notifications.models import Notification


class NotificationRepository(TenantRepository):
    def __init__(self, session: Session, tenant: TenantContext) -> None:
        super().__init__(session, tenant)

    def add(self, row: Notification) -> Notification:
        row.workspace_id = self.workspace_id
        self._session.add(row)
        return row

    def get_by_event_key(
        self,
        *,
        alert_id: UUID,
        event_key: str,
        recipient: str,
    ) -> Notification | None:
        return self._session.scalar(
            select(Notification).where(
                Notification.workspace_id == self.workspace_id,
                Notification.alert_id == alert_id,
                Notification.event_key == event_key,
                Notification.recipient == recipient,
            )
        )

    def latest_for_product_since(
        self,
        product_id: UUID,
        *,
        since: datetime,
    ) -> Notification | None:
        return self._session.scalar(
            select(Notification)
            .join(Alert, Alert.id == Notification.alert_id)
            .where(
                Notification.workspace_id == self.workspace_id,
                Alert.workspace_id == self.workspace_id,
                Alert.product_id == product_id,
                Notification.created_at >= since,
            )
            .order_by(Notification.created_at.desc())
            .limit(1)
        )

    def product_notified_within(
        self,
        product_id: UUID,
        *,
        now: datetime,
        cooldown_hours: int,
    ) -> bool:
        since = now - timedelta(hours=cooldown_hours)
        return self.latest_for_product_since(product_id, since=since) is not None
