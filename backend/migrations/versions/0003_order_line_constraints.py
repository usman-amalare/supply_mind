"""Add order-line quantity and uniqueness constraints.

Revision ID: 0003_order_line_constraints
Revises: 0002_stock_ledger_baseline
Create Date: 2026-12-07

Ensures qty_received cannot exceed qty_ordered and each product appears
at most once per order. Constraint creation is idempotent.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0003_order_line_constraints"
down_revision: str | None = "0002_stock_ledger_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            ALTER TABLE order_lines
            ADD CONSTRAINT ck_order_lines_qty_received_lte_ordered
            CHECK (qty_received <= qty_ordered);
        EXCEPTION
            WHEN duplicate_object THEN NULL;
        END $$;
        """
    )
    op.execute(
        """
        DO $$
        BEGIN
            ALTER TABLE order_lines
            ADD CONSTRAINT uq_order_lines_order_product
            UNIQUE (workspace_id, order_id, product_id);
        EXCEPTION
            WHEN duplicate_object THEN NULL;
            WHEN duplicate_table THEN NULL;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE order_lines
        DROP CONSTRAINT IF EXISTS uq_order_lines_order_product
        """
    )
    op.execute(
        """
        ALTER TABLE order_lines
        DROP CONSTRAINT IF EXISTS ck_order_lines_qty_received_lte_ordered
        """
    )
