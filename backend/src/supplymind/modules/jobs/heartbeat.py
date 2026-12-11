"""Worker liveness rows for platform-admin health (not ops-token gated)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from supplymind.db.base import Base
from supplymind.db.mixins import TimestampMixin


class WorkerHeartbeat(TimestampMixin, Base):
    __tablename__ = "worker_heartbeats"

    worker_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    hostname: Mapped[str | None] = mapped_column(String(255))


def upsert_worker_heartbeat(
    session: Session,
    *,
    worker_id: str,
    hostname: str | None,
    now: datetime,
) -> None:
    row = session.get(WorkerHeartbeat, worker_id)
    if row is None:
        session.add(
            WorkerHeartbeat(worker_id=worker_id, last_seen_at=now, hostname=hostname)
        )
    else:
        row.last_seen_at = now
        row.hostname = hostname
        row.updated_at = now


def latest_worker_heartbeat(session: Session) -> WorkerHeartbeat | None:
    return session.scalar(
        select(WorkerHeartbeat).order_by(WorkerHeartbeat.last_seen_at.desc()).limit(1)
    )


def count_recent_workers(session: Session, *, since: datetime) -> int:
    return int(
        session.scalar(
            select(func.count())
            .select_from(WorkerHeartbeat)
            .where(WorkerHeartbeat.last_seen_at >= since)
        )
        or 0
    )
