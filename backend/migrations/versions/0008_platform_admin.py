"""Platform administrator flag, workspace suspension, worker heartbeats.

Revision ID: 0008_platform_admin
Revises: 0007_notification_recipients
Create Date: 2026-12-11

Justification: Platform administration is separate from workspace membership
(D-042). Workspace owners are not platform admins. Suspension is enforced on
tenant AuthContext. Worker heartbeats are optional liveness for /platform-admin
health (not /ops/jobs).
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0008_platform_admin"
down_revision: str | None = "0007_notification_recipients"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE users
        ADD COLUMN IF NOT EXISTS is_platform_admin BOOLEAN NOT NULL DEFAULT false
        """
    )
    op.execute(
        """
        ALTER TABLE workspaces
        ADD COLUMN IF NOT EXISTS suspended_at TIMESTAMPTZ
        """
    )
    op.execute(
        """
        ALTER TABLE workspaces
        ADD COLUMN IF NOT EXISTS suspended_reason VARCHAR(500)
        """
    )
    op.execute(
        """
        ALTER TABLE workspaces
        ADD COLUMN IF NOT EXISTS suspended_by_user_id UUID REFERENCES users (id)
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_workspaces_suspended_at
        ON workspaces (suspended_at)
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_users_is_platform_admin
        ON users (is_platform_admin)
        WHERE is_platform_admin = true
        """
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS worker_heartbeats (
            worker_id VARCHAR(128) PRIMARY KEY,
            last_seen_at TIMESTAMPTZ NOT NULL,
            hostname VARCHAR(255),
            created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS worker_heartbeats")
    op.execute("DROP INDEX IF EXISTS ix_users_is_platform_admin")
    op.execute("DROP INDEX IF EXISTS ix_workspaces_suspended_at")
    op.execute("ALTER TABLE workspaces DROP COLUMN IF EXISTS suspended_by_user_id")
    op.execute("ALTER TABLE workspaces DROP COLUMN IF EXISTS suspended_reason")
    op.execute("ALTER TABLE workspaces DROP COLUMN IF EXISTS suspended_at")
    op.execute("ALTER TABLE users DROP COLUMN IF EXISTS is_platform_admin")
