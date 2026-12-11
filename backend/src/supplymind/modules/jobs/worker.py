"""In-process job worker: claim, dispatch, retry, recover, graceful stop."""

from __future__ import annotations

import logging
import signal
import socket
import time
import uuid
from dataclasses import dataclass
from datetime import timedelta
from types import FrameType
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from supplymind.clock import Clock, SystemClock
from supplymind.config import Settings
from supplymind.core.logging import job_id_var, request_id_var
from supplymind.db.enums import JobStatus
from supplymind.modules.jobs.backoff import retry_delay
from supplymind.modules.jobs.errors import PermanentJobError, TransientJobError
from supplymind.modules.jobs.handlers import dispatch
from supplymind.modules.jobs.repository import JobRepository

_logger = logging.getLogger("supplymind.jobs.worker")


@dataclass(slots=True)
class WorkerStats:
    claimed: int = 0
    succeeded: int = 0
    failed: int = 0
    retried: int = 0
    recovered: int = 0


class Worker:
    def __init__(
        self,
        session_factory: sessionmaker[Session],
        settings: Settings,
        *,
        clock: Clock | None = None,
        worker_id: str | None = None,
        stop_when_idle: bool = False,
        max_cycles: int | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._settings = settings
        self._clock = clock or SystemClock()
        self._worker_id = worker_id or _default_worker_id()
        self._stop_when_idle = stop_when_idle
        self._max_cycles = max_cycles
        self._stopping = False
        self.stats = WorkerStats()

    @property
    def worker_id(self) -> str:
        return self._worker_id

    def request_stop(self) -> None:
        self._stopping = True

    def install_signal_handlers(self) -> None:
        def _handle(signum: int, frame: FrameType | None) -> None:
            del frame
            _logger.info("shutdown signal received signal=%s", signum)
            self.request_stop()

        signal.signal(signal.SIGINT, _handle)
        signal.signal(signal.SIGTERM, _handle)

    def run(self) -> WorkerStats:
        _logger.info("worker started worker_id=%s", self._worker_id)
        cycles = 0
        while not self._stopping:
            cycles += 1
            recovered = self.recover_abandoned()
            self.stats.recovered += recovered
            self._beat()
            processed = self.run_once()
            if self._max_cycles is not None and cycles >= self._max_cycles:
                break
            if processed == 0:
                if self._stop_when_idle:
                    break
                time.sleep(self._settings.job_poll_interval_seconds)
        _logger.info(
            "worker stopped worker_id=%s claimed=%s succeeded=%s failed=%s retried=%s recovered=%s",
            self._worker_id,
            self.stats.claimed,
            self.stats.succeeded,
            self.stats.failed,
            self.stats.retried,
            self.stats.recovered,
        )
        return self.stats

    def _beat(self) -> None:
        from supplymind.modules.jobs.heartbeat import upsert_worker_heartbeat

        session = self._session_factory()
        try:
            upsert_worker_heartbeat(
                session,
                worker_id=self._worker_id,
                hostname=socket.gethostname(),
                now=self._clock.now(),
            )
            session.commit()
        except Exception:
            session.rollback()
            _logger.warning("worker heartbeat failed worker_id=%s", self._worker_id, exc_info=True)
        finally:
            session.close()

    def recover_abandoned(self) -> int:
        timeout = timedelta(seconds=self._settings.job_lock_timeout_seconds)
        older_than = self._clock.now() - timeout
        with self._session_factory() as session:
            count = JobRepository(session).recover_abandoned(
                older_than=older_than,
                now=self._clock.now(),
            )
            session.commit()
            if count:
                _logger.warning("recovered abandoned jobs count=%s", count)
            return count

    def run_once(self) -> int:
        if self._stopping:
            return 0
        with self._session_factory() as session:
            claimed = JobRepository(session).claim_next(
                worker_id=self._worker_id,
                now=self._clock.now(),
                limit=self._settings.job_batch_size,
            )
            session.commit()
            job_ids = [job.id for job in claimed]
        if not job_ids:
            return 0
        self.stats.claimed += len(job_ids)
        for job_id in job_ids:
            if self._stopping:
                self._requeue_unprocessed(job_id)
                continue
            self._execute(job_id)
        return len(job_ids)

    def _requeue_unprocessed(self, job_id: Any) -> None:
        with self._session_factory() as session:
            job = JobRepository(session).get_for_update(job_id)
            if job is None or job.status != JobStatus.RUNNING:
                return
            if job.locked_by != self._worker_id:
                return
            job.status = JobStatus.PENDING
            job.locked_by = None
            job.locked_at = None
            job.run_at = self._clock.now()
            job.attempts = max(0, job.attempts - 1)
            job.last_error = "Requeued because the worker is shutting down"
            session.commit()

    def _execute(self, job_id: Any) -> None:
        with self._session_factory() as session:
            job = JobRepository(session).get(job_id)
            if job is None or job.status != JobStatus.RUNNING:
                return
            request_token = request_id_var.set(job.request_id or "-")
            job_token = job_id_var.set(str(job.id))
            try:
                _logger.info(
                    "job started type=%s attempt=%s workspace_id=%s",
                    job.job_type,
                    job.attempts,
                    job.workspace_id,
                )
                dispatch(job, session, clock=self._clock, settings=self._settings)
                session.commit()
                self._mark_succeeded(job_id)
                self.stats.succeeded += 1
                _logger.info("job succeeded type=%s", job.job_type)
            except PermanentJobError as exc:
                session.rollback()
                self._mark_failed(job_id, exc.message, terminal=True)
                self.stats.failed += 1
                _logger.warning("job permanent failure type=%s error=%s", job.job_type, exc.message)
            except TransientJobError as exc:
                session.rollback()
                retried = self._mark_failed(job_id, exc.message, terminal=False)
                if retried:
                    self.stats.retried += 1
                else:
                    self.stats.failed += 1
                _logger.warning("job transient failure type=%s error=%s", job.job_type, exc.message)
            except Exception as exc:
                session.rollback()
                message = f"{type(exc).__name__}: {exc}"
                retried = self._mark_failed(job_id, message, terminal=False)
                if retried:
                    self.stats.retried += 1
                else:
                    self.stats.failed += 1
                _logger.exception("job unexpected failure type=%s", job.job_type)
            finally:
                job_id_var.reset(job_token)
                request_id_var.reset(request_token)

    def _mark_succeeded(self, job_id: Any) -> None:
        with self._session_factory() as session:
            job = JobRepository(session).get_for_update(job_id)
            if job is None:
                return
            now = self._clock.now()
            job.status = JobStatus.SUCCEEDED
            job.completed_at = now
            job.locked_by = None
            job.locked_at = None
            job.last_error = None
            session.commit()

    def _mark_failed(self, job_id: Any, error: str, *, terminal: bool) -> bool:
        """Mark failed or schedule retry. Returns True when a retry was scheduled."""
        with self._session_factory() as session:
            job = JobRepository(session).get_for_update(job_id)
            if job is None:
                return False
            truncated = error[:2000]
            now = self._clock.now()
            job.last_error = truncated
            job.locked_by = None
            job.locked_at = None
            if terminal or job.attempts >= job.max_attempts:
                job.status = JobStatus.FAILED
                job.completed_at = now
                session.commit()
                return False
            delay = retry_delay(
                attempts=job.attempts,
                base_seconds=self._settings.job_retry_base_seconds,
                max_seconds=self._settings.job_retry_max_seconds,
            )
            job.status = JobStatus.PENDING
            job.run_at = now + delay
            job.completed_at = None
            session.commit()
            return True


def _default_worker_id() -> str:
    host = socket.gethostname()[:40]
    return f"{host}:{uuid.uuid4().hex[:12]}"
