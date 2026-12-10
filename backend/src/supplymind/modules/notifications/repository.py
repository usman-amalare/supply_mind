"""Tenant-scoped notification and recipient persistence."""

from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from supplymind.core.tenancy import TenantContext
from supplymind.db.repository import TenantRepository
from supplymind.modules.alerts.models import Alert
from supplymind.modules.notifications.models import (
    NOTIFICATION_STATUS_SENT,
    Notification,
    NotificationRecipient,
)


class NotificationRepository(TenantRepository):
    def __init__(self, session: Session, tenant: TenantContext) -> None:
        super().__init__(session, tenant)

    def add(self, row: Notification) -> Notification:
        row.workspace_id = self.workspace_id
        self._session.add(row)
        return row

    def get(self, notification_id: UUID) -> Notification | None:
        return self._session.scalar(
            select(Notification).where(
                Notification.workspace_id == self.workspace_id,
                Notification.id == notification_id,
            )
        )

    def get_for_update(self, notification_id: UUID) -> Notification | None:
        return self._session.scalar(
            select(Notification)
            .where(
                Notification.workspace_id == self.workspace_id,
                Notification.id == notification_id,
            )
            .with_for_update()
        )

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

    def latest_sent_for_product_since(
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
                Notification.status == NOTIFICATION_STATUS_SENT,
                Notification.updated_at >= since,
            )
            .order_by(Notification.updated_at.desc())
            .limit(1)
        )

    def product_sent_within(
        self,
        product_id: UUID,
        *,
        now: datetime,
        cooldown_hours: int,
    ) -> Notification | None:
        since = now - timedelta(hours=cooldown_hours)
        return self.latest_sent_for_product_since(product_id, since=since)

    def lock_product_delivery(self, product_id: UUID) -> None:
        """Serialize delivery decisions for one workspace product (cooldown safety)."""
        key = f"{self.workspace_id}:{product_id}:notification-delivery"
        self._session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"), {"key": key})

    # --- recipient verification ---

    def add_recipient(self, row: NotificationRecipient) -> NotificationRecipient:
        row.workspace_id = self.workspace_id
        self._session.add(row)
        return row

    def get_recipient(self, email: str) -> NotificationRecipient | None:
        return self._session.scalar(
            select(NotificationRecipient).where(
                NotificationRecipient.workspace_id == self.workspace_id,
                NotificationRecipient.email == email,
            )
        )

    def get_recipient_for_update(self, email: str) -> NotificationRecipient | None:
        return self._session.scalar(
            select(NotificationRecipient)
            .where(
                NotificationRecipient.workspace_id == self.workspace_id,
                NotificationRecipient.email == email,
            )
            .with_for_update()
        )

    def list_recipients(self) -> list[NotificationRecipient]:
        return list(
            self._session.scalars(
                select(NotificationRecipient).where(
                    NotificationRecipient.workspace_id == self.workspace_id
                )
            )
        )

    def delete_recipient(self, row: NotificationRecipient) -> None:
        self._session.delete(row)

    def sync_emails(self, emails: list[str]) -> None:
        """Ensure rows exist for listed emails; drop verification for removed addresses."""
        from supplymind.core.ids import new_id

        wanted = set(emails)
        existing = {row.email: row for row in self.list_recipients()}
        for email, row in existing.items():
            if email not in wanted:
                self.delete_recipient(row)
        for email in wanted:
            if email not in existing:
                self.add_recipient(
                    NotificationRecipient(
                        id=new_id(),
                        email=email,
                        verified_at=None,
                        verification_token_hash=None,
                        token_expires_at=None,
                    )
                )
            else:
                # Replacing prefs with the same address keeps verification.
                # A removed-then-readded address is a new row above.
                pass
