"""Notification attempts. Delivery is deferred to Stage 13 (SMTP).

``event_key`` distinguishes multiple escalations on one alert, e.g.
``escalated:medium:high`` vs ``escalated:high:critical``, while keeping
idempotent uniqueness per (alert, event_key, recipient).
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from supplymind.db.base import Base
from supplymind.db.enums import NotificationEvent, pg_enum
from supplymind.db.mixins import TimestampMixin, UUIDPrimaryKeyMixin, WorkspaceIdMixin

# Delivery deferred until Stage 13 SMTP. Never mark as sent in Stage 11.
NOTIFICATION_STATUS_PENDING_DELIVERY = "pending_delivery"


class Notification(UUIDPrimaryKeyMixin, WorkspaceIdMixin, TimestampMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_notifications_workspace_id"),
        UniqueConstraint(
            "alert_id",
            "event_key",
            "recipient",
            name="uq_notifications_alert_event_key_recipient",
        ),
        ForeignKeyConstraint(
            ["workspace_id", "alert_id"],
            ["alerts.workspace_id", "alerts.id"],
            name="fk_notifications_alert",
        ),
    )

    alert_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    event: Mapped[NotificationEvent] = mapped_column(
        pg_enum(NotificationEvent, "ck_notifications_event"),
        nullable=False,
    )
    event_key: Mapped[str] = mapped_column(String(120), nullable=False)
    recipient: Mapped[str] = mapped_column(String(320), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(Text)
    provider_message_id: Mapped[str | None] = mapped_column(String(255))
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
