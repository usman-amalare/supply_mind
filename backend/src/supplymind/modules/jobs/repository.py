"""Job persistence and SKIP LOCKED claiming."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from supplymind.db.enums import JobStatus
from supplymind.modules.jobs.models import Job


class JobRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, job: Job) -> Job:
        self._session.add(job)
        return job

    def get(self, job_id: UUID) -> Job | None:
        return self._session.get(Job, job_id)

    def get_for_update(self, job_id: UUID) -> Job | None:
        return self._session.scalars(select(Job).where(Job.id == job_id).with_for_update()).first()

    def claim_next(
        self,
        *,
        worker_id: str,
        now: datetime,
        limit: int = 1,
    ) -> list[Job]:
        """Atomically claim due pending jobs with FOR UPDATE SKIP LOCKED."""
        if limit < 1:
            return []
        candidate_ids = list(
            self._session.scalars(
                select(Job.id)
                .where(
                    Job.status == JobStatus.PENDING,
                    Job.run_at <= now,
                )
                .order_by(Job.priority.asc(), Job.run_at.asc(), Job.created_at.asc())
                .limit(limit)
                .with_for_update(skip_locked=True)
            ).all()
        )
        if not candidate_ids:
            return []
        claimed: list[Job] = []
        for job_id in candidate_ids:
            job = self._session.get(Job, job_id)
            if job is None or job.status != JobStatus.PENDING:
                continue
            job.status = JobStatus.RUNNING
            job.locked_by = worker_id
            job.locked_at = now
            job.started_at = now
            job.attempts = job.attempts + 1
            job.last_error = None
            claimed.append(job)
        return claimed

    def recover_abandoned(
        self,
        *,
        older_than: datetime,
        now: datetime,
    ) -> int:
        """Return abandoned running jobs to pending when the lock is stale."""
        rows = list(
            self._session.scalars(
                select(Job)
                .where(
                    Job.status == JobStatus.RUNNING,
                    Job.locked_at.is_not(None),
                    Job.locked_at < older_than,
                )
                .with_for_update(skip_locked=True)
            ).all()
        )
        for job in rows:
            previous = job.last_error or "none"
            job.status = JobStatus.PENDING
            job.locked_by = None
            job.locked_at = None
            job.run_at = now
            job.last_error = f"Recovered abandoned lock; previous error: {previous}"[:2000]
        return len(rows)

    def count_by_status(self) -> dict[str, int]:
        rows = self._session.execute(select(Job.status, func.count()).group_by(Job.status)).all()
        return {status.value: count for status, count in rows}

    def count_by_type(self) -> list[tuple[str, int]]:
        rows = self._session.execute(
            select(Job.job_type, func.count()).group_by(Job.job_type).order_by(Job.job_type.asc())
        ).all()
        return [(str(job_type), int(count)) for job_type, count in rows]

    def count_failed_by_type(self) -> list[tuple[str, int]]:
        rows = self._session.execute(
            select(Job.job_type, func.count())
            .where(Job.status == JobStatus.FAILED)
            .group_by(Job.job_type)
            .order_by(Job.job_type.asc())
        ).all()
        return [(str(job_type), int(count)) for job_type, count in rows]

    def count_retry_exhausted(self) -> int:
        """Failed jobs that have consumed their attempt budget."""
        value = self._session.scalar(
            select(func.count())
            .select_from(Job)
            .where(
                Job.status == JobStatus.FAILED,
                Job.attempts >= Job.max_attempts,
            )
        )
        return int(value or 0)

    def count_abandoned_running(self, *, older_than: datetime) -> int:
        value = self._session.scalar(
            select(func.count())
            .select_from(Job)
            .where(
                Job.status == JobStatus.RUNNING,
                Job.locked_at.is_not(None),
                Job.locked_at < older_than,
            )
        )
        return int(value or 0)

    def active_dedupe_exists(self, dedupe_key: str) -> bool:
        stmt = (
            select(Job.id)
            .where(
                Job.dedupe_key == dedupe_key,
                Job.status.in_((JobStatus.PENDING, JobStatus.RUNNING)),
            )
            .limit(1)
        )
        return self._session.scalars(stmt).first() is not None

    def list_for_workspace(
        self,
        workspace_id: UUID,
        *,
        limit: int = 50,
    ) -> list[Job]:
        stmt = (
            select(Job)
            .where(Job.workspace_id == workspace_id)
            .order_by(Job.created_at.desc())
            .limit(limit)
        )
        return list(self._session.scalars(stmt))
