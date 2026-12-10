"""Alert lifecycle: triggering_band and multi-escalation notification keys.

Revision ID: 0006_alert_lifecycle
Revises: 0005_seed_seasonal_events
Create Date: 2026-12-10

Fresh installs already include these columns from current models after this
revision is the head; the upgrade is idempotent for databases that applied 0005.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0006_alert_lifecycle"
down_revision: str | None = "0005_seed_seasonal_events"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE alerts
        ADD COLUMN IF NOT EXISTS triggering_band VARCHAR(40)
        """
    )
    op.execute(
        """
        ALTER TABLE notifications
        ADD COLUMN IF NOT EXISTS event_key VARCHAR(120)
        """
    )
    op.execute(
        """
        UPDATE notifications
        SET event_key = event::text
        WHERE event_key IS NULL
        """
    )
    op.execute(
        """
        ALTER TABLE notifications
        ALTER COLUMN event_key SET NOT NULL
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'uq_notifications_alert_event_recipient'
            ) THEN
                ALTER TABLE notifications
                DROP CONSTRAINT uq_notifications_alert_event_recipient;
            END IF;
        END $$;
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'uq_notifications_alert_event_key_recipient'
            ) THEN
                ALTER TABLE notifications
                ADD CONSTRAINT uq_notifications_alert_event_key_recipient
                UNIQUE (alert_id, event_key, recipient);
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE notifications
        DROP CONSTRAINT IF EXISTS uq_notifications_alert_event_key_recipient
        """
    )
    # Collapse multi-step escalations so the legacy (alert_id, event, recipient)
    # uniqueness can be restored. Keep one row per group.
    op.execute(
        """
        DELETE FROM notifications
        WHERE id IN (
            SELECT id FROM (
                SELECT id,
                       ROW_NUMBER() OVER (
                           PARTITION BY alert_id, event, recipient
                           ORDER BY created_at ASC, id ASC
                       ) AS rn
                FROM notifications
            ) ranked
            WHERE rn > 1
        )
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'uq_notifications_alert_event_recipient'
            ) THEN
                ALTER TABLE notifications
                ADD CONSTRAINT uq_notifications_alert_event_recipient
                UNIQUE (alert_id, event, recipient);
            END IF;
        END $$;
        """
    )
    op.execute("ALTER TABLE notifications DROP COLUMN IF EXISTS event_key")
    op.execute("ALTER TABLE alerts DROP COLUMN IF EXISTS triggering_band")
