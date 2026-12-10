"""Enqueue, cancel, and operational summary for background jobs."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.errors import AppError
from supplymind.core.ids import new_id
from supplymind.db.enums import JobStatus
from supplymind.modules.jobs.handlers import get_job_type, validate_payload
from supplymind.modules.jobs.models import Job
from supplymind.modules.jobs.repository import JobRepository

JsonObject = dict[str, object]


class JobService:
    def __init__(
        self,
        session: Session,
        *,
        clock: Clock,
        settings: Settings,
    ) -> None:
        self._session = session
        self._repo = JobRepository(session)
        self._clock = clock
        self._settings = settings

    def enqueue(
        self,
        *,
        job_type: str,
        payload: JsonObject | None = None,
        workspace_id: UUID | None = None,
        dedupe_key: str | None = None,
        run_at: datetime | None = None,
        priority: int | None = None,
        max_attempts: int | None = None,
        request_id: str | None = None,
    ) -> Job:
        spec = get_job_type(job_type)
        if spec is None:
            raise AppError(
                "unknown_job_type",
                "Unknown job type.",
                status_code=422,
                details={"job_type": job_type},
            )
        if spec.requires_workspace and workspace_id is None:
            raise AppError(
                "workspace_required",
                "This job type requires a workspace_id.",
                status_code=422,
                details={"job_type": job_type},
            )
        if (
            workspace_id is not None
            and dedupe_key is not None
            and str(workspace_id) not in dedupe_key
        ):
            # Tenant dedupe keys must include workspace id (D-006).
            raise AppError(
                "invalid_dedupe_key",
                "Tenant job dedupe keys must include the workspace id.",
                status_code=422,
            )
        try:
            clean_payload = validate_payload(job_type, payload or {})
        except Exception as exc:
            raise AppError(
                "invalid_job_payload",
                "Job payload is invalid.",
                status_code=422,
                details={"job_type": job_type},
            ) from exc

        attempts_cap = max_attempts if max_attempts is not None else self._settings.job_max_attempts
        if attempts_cap < 1:
            raise AppError(
                "validation_error",
                "Request validation failed",
                status_code=422,
                details={"field": "max_attempts"},
            )
        job_priority = priority if priority is not None else self._settings.job_default_priority
        scheduled = run_at if run_at is not None else self._clock.now()
        if scheduled.tzinfo is None:
            raise AppError(
                "validation_error",
                "Request validation failed",
                status_code=422,
                details={"field": "run_at", "reason": "timezone_required"},
            )

        if dedupe_key is not None and self._repo.active_dedupe_exists(dedupe_key):
            raise AppError(
                "duplicate_job",
                "An active job with this dedupe key already exists.",
                status_code=409,
                details={"dedupe_key": dedupe_key},
            )

        job = Job(
            id=new_id(),
            workspace_id=workspace_id,
            job_type=job_type,
            payload=clean_payload,
            dedupe_key=dedupe_key,
            run_at=scheduled,
            status=JobStatus.PENDING,
            attempts=0,
            max_attempts=attempts_cap,
            priority=job_priority,
            request_id=request_id,
        )
        try:
            self._repo.add(job)
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            raise AppError(
                "duplicate_job",
                "An active job with this dedupe key already exists.",
                status_code=409,
                details={"dedupe_key": dedupe_key},
            ) from None
        except Exception:
            self._session.rollback()
            raise
        self._session.refresh(job)
        return job

    def cancel(self, job_id: UUID) -> Job:
        job = self._repo.get_for_update(job_id)
        if job is None:
            raise AppError("not_found", "Resource not found.", status_code=404)
        if job.status != JobStatus.PENDING:
            raise AppError(
                "job_not_cancellable",
                "Only pending jobs can be cancelled.",
                status_code=409,
                details={"status": job.status.value},
            )
        job.status = JobStatus.CANCELLED
        job.completed_at = self._clock.now()
        job.locked_by = None
        job.locked_at = None
        self._session.commit()
        self._session.refresh(job)
        return job

    def get(self, job_id: UUID) -> Job | None:
        return self._repo.get(job_id)

    def summary(self) -> dict[str, object]:
        from datetime import timedelta

        from sqlalchemy import func, select

        from supplymind.modules.notifications.models import (
            NOTIFICATION_STATUS_DEFERRED,
            NOTIFICATION_STATUS_FAILED,
            NOTIFICATION_STATUS_PENDING_DELIVERY,
            NOTIFICATION_STATUS_SENDING,
            NOTIFICATION_STATUS_SENT,
            Notification,
        )

        counts = self._repo.count_by_status()
        now = self._clock.now()
        lock_cutoff = now - timedelta(seconds=self._settings.job_lock_timeout_seconds)

        notification_rows = self._session.execute(
            select(Notification.status, func.count()).group_by(Notification.status)
        ).all()
        notification_counts = {str(status): int(count) for status, count in notification_rows}

        deferred_rows = self._session.execute(
            select(Notification.last_error, func.count())
            .where(
                Notification.status == NOTIFICATION_STATUS_DEFERRED,
                Notification.last_error.is_not(None),
            )
            .group_by(Notification.last_error)
            .order_by(func.count().desc())
            .limit(20)
        ).all()
        deferred_reasons = [
            {"reason": _safe_reason(str(reason)), "count": int(count)}
            for reason, count in deferred_rows
            if reason
        ]

        smtp_failures = int(
            self._session.scalar(
                select(func.count())
                .select_from(Notification)
                .where(
                    Notification.status == NOTIFICATION_STATUS_FAILED,
                    Notification.last_error.is_not(None),
                    Notification.last_error.ilike("smtp%"),
                )
            )
            or 0
        )

        return {
            "counts": {
                "pending": counts.get(JobStatus.PENDING.value, 0),
                "running": counts.get(JobStatus.RUNNING.value, 0),
                "succeeded": counts.get(JobStatus.SUCCEEDED.value, 0),
                "failed": counts.get(JobStatus.FAILED.value, 0),
                "cancelled": counts.get(JobStatus.CANCELLED.value, 0),
            },
            "generated_at": now.isoformat(),
            "by_job_type": [
                {"job_type": job_type, "count": count}
                for job_type, count in self._repo.count_by_type()
            ],
            "failed_by_job_type": [
                {"job_type": job_type, "count": count}
                for job_type, count in self._repo.count_failed_by_type()
            ],
            "retry_exhausted": self._repo.count_retry_exhausted(),
            "abandoned_running": self._repo.count_abandoned_running(older_than=lock_cutoff),
            "notifications": {
                "pending_delivery": notification_counts.get(
                    NOTIFICATION_STATUS_PENDING_DELIVERY, 0
                ),
                "sending": notification_counts.get(NOTIFICATION_STATUS_SENDING, 0),
                "sent": notification_counts.get(NOTIFICATION_STATUS_SENT, 0),
                "deferred": notification_counts.get(NOTIFICATION_STATUS_DEFERRED, 0),
                "failed": notification_counts.get(NOTIFICATION_STATUS_FAILED, 0),
            },
            "deferred_reasons": deferred_reasons,
            "smtp_related_failures": smtp_failures,
        }

    def list_for_workspace(self, workspace_id: UUID, *, limit: int = 50) -> list[Job]:
        return self._repo.list_for_workspace(workspace_id, limit=limit)


def _safe_reason(value: str) -> str:
    """Return a short machine-safe reason code without recipient or body content."""
    cleaned = value.strip().splitlines()[0][:120]
    # Prefer the leading token before detail separators.
    for separator in (":", " ", ";"):
        if separator in cleaned:
            head = cleaned.split(separator, 1)[0].strip()
            if head:
                return head[:64]
    return cleaned or "unknown"
