"""Notification recipient verification table for Stage 13 SMTP delivery.

Revision ID: 0007_notification_recipients
Revises: 0006_alert_lifecycle
Create Date: 2026-12-10

Justification: ``users.email_verified_at`` covers the account login email only.
Workspace notification recipients need a separate, tenant-scoped verification
record. Fresh installs get the table via metadata create_all on new envs that
replay from base after this revision is head; upgrade is idempotent.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0007_notification_recipients"
down_revision: str | None = "0006_alert_lifecycle"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS notification_recipients (
            id UUID PRIMARY KEY,
            workspace_id UUID NOT NULL REFERENCES workspaces (id),
            email VARCHAR(320) NOT NULL,
            verified_at TIMESTAMPTZ,
            verification_token_hash VARCHAR(64),
            token_expires_at TIMESTAMPTZ,
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_notification_recipients_workspace_email
                UNIQUE (workspace_id, email)
        )
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_notification_recipients_workspace_id
        ON notification_recipients (workspace_id)
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS notification_recipients")
