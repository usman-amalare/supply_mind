"""Notification attempts and recipient verification.

Delivery states (application-level ``status`` string):

- ``pending_delivery`` → ``sending`` → ``sent``
- ``pending_delivery`` | ``deferred`` → ``sending`` → ``deferred`` (cooldown / transient)
- ``sending`` → ``failed`` (permanent / exhausted)
- Abandoned ``sending`` recovers to ``pending_delivery``

Cooldown transitions never invent ``sent`` without SMTP acceptance.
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

NOTIFICATION_STATUS_PENDING_DELIVERY = "pending_delivery"
NOTIFICATION_STATUS_SENDING = "sending"
NOTIFICATION_STATUS_SENT = "sent"
NOTIFICATION_STATUS_DEFERRED = "deferred"
NOTIFICATION_STATUS_FAILED = "failed"

NOTIFICATION_DELIVERABLE_STATUSES = frozenset(
    {
        NOTIFICATION_STATUS_PENDING_DELIVERY,
        NOTIFICATION_STATUS_DEFERRED,
        NOTIFICATION_STATUS_SENDING,
    }
)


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


class NotificationRecipient(UUIDPrimaryKeyMixin, WorkspaceIdMixin, TimestampMixin, Base):
    """Per-workspace notification recipient verification state.

    Distinct from ``users.email_verified_at``, which covers the account login email only.
    """

    __tablename__ = "notification_recipients"
    __table_args__ = (
        UniqueConstraint(
            "workspace_id",
            "email",
            name="uq_notification_recipients_workspace_email",
        ),
        ForeignKeyConstraint(
            ["workspace_id"],
            ["workspaces.id"],
            name="fk_notification_recipients_workspace",
        ),
    )

    email: Mapped[str] = mapped_column(String(320), nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verification_token_hash: Mapped[str | None] = mapped_column(String(64))
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
