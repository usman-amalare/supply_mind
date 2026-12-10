"""Seed versioned Nigerian seasonal events into seasonal_events.

Revision ID: 0005_seed_seasonal_events
Revises: 0004_jobs_worker_columns
Create Date: 2026-12-10

Idempotent: skips rows that already match (code, region, starts_on).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from alembic import op
from sqlalchemy import text

revision: str = "0005_seed_seasonal_events"
down_revision: str | None = "0004_jobs_worker_columns"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_DATA = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "supplymind"
    / "modules"
    / "signals"
    / "data"
    / "nigeria_seasonal_events_v1.json"
)


def upgrade() -> None:
    payload = json.loads(_DATA.read_text(encoding="utf-8"))
    conn = op.get_bind()
    for event in payload["events"]:
        exists = conn.execute(
            text(
                """
                SELECT 1 FROM seasonal_events
                WHERE code = :code AND region = :region AND starts_on = :starts_on
                """
            ),
            {
                "code": event["code"],
                "region": event["region"],
                "starts_on": event["starts_on"],
            },
        ).first()
        if exists:
            continue
        conn.execute(
            text(
                """
                INSERT INTO seasonal_events (
                    id, code, name, region, source_note, needs_verification,
                    starts_on, ends_on, rule_note, created_at, updated_at
                ) VALUES (
                    gen_random_uuid(), :code, :name, :region, :source_note,
                    :needs_verification, :starts_on, :ends_on, :rule_note,
                    NOW(), NOW()
                )
                """
            ),
            {
                "code": event["code"],
                "name": event["name"],
                "region": event["region"],
                "source_note": event["source_note"],
                "needs_verification": bool(event["needs_verification"]),
                "starts_on": event["starts_on"],
                "ends_on": event["ends_on"],
                "rule_note": event.get("rule_note"),
            },
        )


def downgrade() -> None:
    # Only remove rows whose source_note mentions the v1 dataset provenance markers.
    op.execute(
        text(
            """
            DELETE FROM seasonal_events
            WHERE source_note LIKE '%retrieved 2026-12-10%'
               OR source_note LIKE '%Placeholder occurrence marked needs_verification%'
            """
        )
    )
