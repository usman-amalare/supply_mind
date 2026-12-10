"""Add job worker columns and cancelled status.

Revision ID: 0004_jobs_worker_columns
Revises: 0003_order_line_constraints
Create Date: 2026-12-07

Fresh upgrades through 0001 already create these columns from current models.
This revision is idempotent for databases that applied earlier heads.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0004_jobs_worker_columns"
down_revision: str | None = "0003_order_line_constraints"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE jobs
        ADD COLUMN IF NOT EXISTS max_attempts INTEGER NOT NULL DEFAULT 5
        """
    )
    op.execute(
        """
        ALTER TABLE jobs
        ADD COLUMN IF NOT EXISTS priority INTEGER NOT NULL DEFAULT 100
        """
    )
    op.execute(
        """
        ALTER TABLE jobs
        ADD COLUMN IF NOT EXISTS started_at TIMESTAMPTZ
        """
    )
    op.execute(
        """
        ALTER TABLE jobs
        ADD COLUMN IF NOT EXISTS completed_at TIMESTAMPTZ
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            ALTER TABLE jobs
            ADD CONSTRAINT max_attempts_positive CHECK (max_attempts >= 1);
        EXCEPTION
            WHEN duplicate_object THEN NULL;
        END $$;
        """
    )
    op.execute("ALTER TABLE jobs DROP CONSTRAINT IF EXISTS ck_jobs_status")
    op.execute(
        """
        ALTER TABLE jobs
        ADD CONSTRAINT ck_jobs_status
        CHECK (status IN ('pending', 'running', 'succeeded', 'failed', 'cancelled'))
        """
    )
    op.execute("DROP INDEX IF EXISTS ix_jobs_pending_run_at")
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_jobs_pending_run_at
        ON jobs (priority, run_at)
        WHERE status = 'pending'
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_jobs_pending_run_at")
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_jobs_pending_run_at
        ON jobs (run_at)
        WHERE status = 'pending'
        """
    )
    # Pre-Stage-7 status set had no cancelled; map those rows before tightening the check.
    op.execute("UPDATE jobs SET status = 'failed' WHERE status = 'cancelled'")
    op.execute("ALTER TABLE jobs DROP CONSTRAINT IF EXISTS ck_jobs_status")
    op.execute(
        """
        ALTER TABLE jobs
        ADD CONSTRAINT ck_jobs_status
        CHECK (status IN ('pending', 'running', 'succeeded', 'failed'))
        """
    )
    op.execute("ALTER TABLE jobs DROP CONSTRAINT IF EXISTS max_attempts_positive")
    op.execute("ALTER TABLE jobs DROP COLUMN IF EXISTS completed_at")
    op.execute("ALTER TABLE jobs DROP COLUMN IF EXISTS started_at")
    op.execute("ALTER TABLE jobs DROP COLUMN IF EXISTS priority")
    op.execute("ALTER TABLE jobs DROP COLUMN IF EXISTS max_attempts")
