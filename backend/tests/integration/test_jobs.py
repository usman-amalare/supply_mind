"""PostgreSQL job queue: claim, concurrency, retry, recovery, isolation."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from supplymind.clock import FrozenClock
from supplymind.db.enums import JobStatus
from supplymind.db.session import make_engine, make_session_factory
from supplymind.main import create_app
from supplymind.modules.jobs.errors import PermanentJobError, TransientJobError
from supplymind.modules.jobs.handlers import register_test_handler
from supplymind.modules.jobs.models import Job
from supplymind.modules.jobs.repository import JobRepository
from supplymind.modules.jobs.service import JobService
from supplymind.modules.jobs.worker import Worker
from supplymind.modules.workspaces.models import Workspace
from tests.integration.test_identity import _START, make_client
from tests.support import build_settings


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(_START)


@pytest.fixture
def session_factory(database_url: str) -> Iterator:
    engine = make_engine(database_url)
    factory = make_session_factory(engine)
    try:
        yield factory
    finally:
        engine.dispose()


def _workspace(session: Session, name: str) -> Workspace:
    row = Workspace(name=name)
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def _service(session: Session, clock: FrozenClock, **overrides: object) -> JobService:
    params: dict[str, object] = {
        "job_max_attempts": 3,
        "job_retry_base_seconds": 10,
        "job_retry_max_seconds": 100,
        "job_lock_timeout_seconds": 60,
        "job_batch_size": 5,
        "job_poll_interval_seconds": 0.01,
    }
    params.update(overrides)
    return JobService(session, clock=clock, settings=build_settings(**params))


def _cancel_active_jobs(session_factory) -> None:
    """Shared Testcontainers DB retains rows across tests; clear active queue noise."""
    with session_factory() as session:
        rows = list(
            session.scalars(
                select(Job).where(Job.status.in_((JobStatus.PENDING, JobStatus.RUNNING)))
            ).all()
        )
        now = _START
        for row in rows:
            row.status = JobStatus.CANCELLED
            row.locked_by = None
            row.locked_at = None
            row.completed_at = now
        session.commit()


def test_enqueue_claim_and_succeed(session_factory, clock: FrozenClock) -> None:
    _cancel_active_jobs(session_factory)
    with session_factory() as session:
        service = _service(session, clock)
        job = service.enqueue(job_type="system.ping", payload={"message": "hi"})
        assert job.status == JobStatus.PENDING

    settings = build_settings(job_batch_size=1, job_poll_interval_seconds=0.01)
    worker = Worker(
        session_factory,
        settings,
        clock=clock,
        worker_id="w1",
        stop_when_idle=True,
        max_cycles=3,
    )
    stats = worker.run()
    assert stats.succeeded == 1

    with session_factory() as session:
        done = JobRepository(session).get(job.id)
        assert done is not None
        assert done.status == JobStatus.SUCCEEDED
        assert done.attempts == 1
        assert done.completed_at is not None
        assert done.locked_by is None


def test_concurrent_workers_claim_distinct_jobs(session_factory, clock: FrozenClock) -> None:
    _cancel_active_jobs(session_factory)
    with session_factory() as session:
        service = _service(session, clock)
        first = service.enqueue(job_type="system.ping", payload={})
        second = service.enqueue(job_type="system.ping", payload={})

    with session_factory() as left, session_factory() as right:
        claimed_left = JobRepository(left).claim_next(worker_id="left", now=clock.now(), limit=1)
        claimed_right = JobRepository(right).claim_next(worker_id="right", now=clock.now(), limit=1)
        left.commit()
        right.commit()

    assert len(claimed_left) == 1
    assert len(claimed_right) == 1
    assert claimed_left[0].id != claimed_right[0].id
    assert {claimed_left[0].id, claimed_right[0].id} == {first.id, second.id}


def test_dedupe_prevents_duplicate_active_jobs(session_factory, clock: FrozenClock) -> None:
    with session_factory() as session:
        service = _service(session, clock)
        service.enqueue(job_type="system.ping", payload={}, dedupe_key="ping:once")
        with pytest.raises(Exception) as exc:
            service.enqueue(job_type="system.ping", payload={}, dedupe_key="ping:once")
        assert getattr(exc.value, "code", None) == "duplicate_job"


def test_retry_then_terminal_failure(session_factory, clock: FrozenClock) -> None:
    _cancel_active_jobs(session_factory)

    class EmptyPayload(BaseModel):
        model_config = ConfigDict(extra="forbid")

    calls = {"n": 0}

    def flaky(job, session, *, clock, settings) -> None:  # type: ignore[no-untyped-def]
        del job, session, clock, settings
        calls["n"] += 1
        raise TransientJobError("temporary")

    unregister = register_test_handler(
        "test.flaky",
        payload_model=EmptyPayload,
        handler=flaky,
    )
    try:
        with session_factory() as session:
            service = _service(session, clock, job_max_attempts=2)
            job = service.enqueue(job_type="test.flaky", payload={})

        settings = build_settings(
            job_max_attempts=2,
            job_retry_base_seconds=10,
            job_retry_max_seconds=100,
            job_batch_size=1,
            job_poll_interval_seconds=0.01,
        )
        worker = Worker(
            session_factory,
            settings,
            clock=clock,
            worker_id="retry-w",
            stop_when_idle=True,
            max_cycles=1,
        )
        worker.run_once()
        with session_factory() as session:
            mid = JobRepository(session).get(job.id)
            assert mid is not None
            assert mid.status == JobStatus.PENDING
            assert mid.attempts == 1
            assert mid.run_at > clock.now()

        clock.advance(timedelta(seconds=15))
        worker.run_once()
        with session_factory() as session:
            done = JobRepository(session).get(job.id)
            assert done is not None
            assert done.status == JobStatus.FAILED
            assert done.attempts == 2
            assert done.last_error is not None
        assert calls["n"] == 2
    finally:
        unregister()


def test_permanent_failure_is_not_retried(session_factory, clock: FrozenClock) -> None:
    _cancel_active_jobs(session_factory)

    class EmptyPayload(BaseModel):
        model_config = ConfigDict(extra="forbid")

    def boom(job, session, *, clock, settings) -> None:  # type: ignore[no-untyped-def]
        del job, session, clock, settings
        raise PermanentJobError("bad payload semantics")

    unregister = register_test_handler(
        "test.permanent",
        payload_model=EmptyPayload,
        handler=boom,
    )
    try:
        with session_factory() as session:
            job = _service(session, clock, job_max_attempts=5).enqueue(
                job_type="test.permanent",
                payload={},
            )
        settings = build_settings(job_batch_size=1, job_max_attempts=5)
        Worker(
            session_factory,
            settings,
            clock=clock,
            worker_id="perm",
            stop_when_idle=True,
            max_cycles=2,
        ).run()
        with session_factory() as session:
            done = JobRepository(session).get(job.id)
            assert done is not None
            assert done.status == JobStatus.FAILED
            assert done.attempts == 1
    finally:
        unregister()


def test_abandoned_job_recovery(session_factory, clock: FrozenClock) -> None:
    _cancel_active_jobs(session_factory)
    with session_factory() as session:
        job = _service(session, clock).enqueue(
            job_type="system.ping",
            payload={},
            dedupe_key=f"abandon:{uuid4()}",
        )
        locked = JobRepository(session).get_for_update(job.id)
        assert locked is not None
        locked.status = JobStatus.RUNNING
        locked.locked_by = "dead-worker"
        locked.locked_at = clock.now()
        locked.started_at = clock.now()
        locked.attempts = 1
        session.commit()

    clock.advance(timedelta(seconds=120))
    settings = build_settings(job_lock_timeout_seconds=60, job_batch_size=10)
    worker = Worker(session_factory, settings, clock=clock, worker_id="rescuer")
    recovered = worker.recover_abandoned()
    assert recovered >= 1
    worker.run_once()
    with session_factory() as session:
        done = JobRepository(session).get(job.id)
        assert done is not None
        assert done.status == JobStatus.SUCCEEDED


def test_graceful_shutdown_requeues_claimed_job(session_factory, clock: FrozenClock) -> None:
    _cancel_active_jobs(session_factory)
    with session_factory() as session:
        job = _service(session, clock).enqueue(job_type="system.ping", payload={})

    settings = build_settings(job_batch_size=1)
    worker = Worker(session_factory, settings, clock=clock, worker_id="shut")
    with session_factory() as session:
        claimed = JobRepository(session).claim_next(
            worker_id=worker.worker_id,
            now=clock.now(),
            limit=1,
        )
        session.commit()
        assert len(claimed) == 1
        assert claimed[0].id == job.id
    worker.request_stop()
    worker._requeue_unprocessed(job.id)  # noqa: SLF001 — shutdown path under test
    with session_factory() as session:
        row = JobRepository(session).get(job.id)
        assert row is not None
        assert row.status == JobStatus.PENDING
        assert row.locked_by is None
        assert row.attempts == 0


def test_invalid_payload_rejected_at_enqueue(session_factory, clock: FrozenClock) -> None:
    with session_factory() as session:
        service = _service(session, clock)
        with pytest.raises(Exception) as exc:
            service.enqueue(job_type="system.ping", payload={"message": 1})
        assert getattr(exc.value, "code", None) == "invalid_job_payload"
        with pytest.raises(Exception) as exc2:
            service.enqueue(job_type="not.registered", payload={})
        assert getattr(exc2.value, "code", None) == "unknown_job_type"


def test_tenant_jobs_are_workspace_scoped(session_factory, clock: FrozenClock) -> None:
    class EmptyPayload(BaseModel):
        model_config = ConfigDict(extra="forbid")

    def ok(job, session, *, clock, settings) -> None:  # type: ignore[no-untyped-def]
        del job, session, clock, settings

    unregister = register_test_handler(
        "test.tenant",
        payload_model=EmptyPayload,
        handler=ok,
        requires_workspace=True,
    )
    try:
        with session_factory() as session:
            left = _workspace(session, "Jobs Left")
            right = _workspace(session, "Jobs Right")
            service = _service(session, clock)
            with pytest.raises(Exception) as missing:
                service.enqueue(job_type="test.tenant", payload={})
            assert getattr(missing.value, "code", None) == "workspace_required"
            job = service.enqueue(
                job_type="test.tenant",
                payload={},
                workspace_id=left.id,
                dedupe_key=f"{left.id}:tenant-ping",
            )
            listed_left = service.list_for_workspace(left.id)
            listed_right = service.list_for_workspace(right.id)
            assert [row.id for row in listed_left] == [job.id]
            assert listed_right == []
    finally:
        unregister()


def test_cancel_pending_job(session_factory, clock: FrozenClock) -> None:
    with session_factory() as session:
        service = _service(session, clock)
        job = service.enqueue(job_type="system.ping", payload={})
        cancelled = service.cancel(job.id)
        assert cancelled.status == JobStatus.CANCELLED
        with pytest.raises(Exception) as exc:
            service.cancel(job.id)
        assert getattr(exc.value, "code", None) == "job_not_cancellable"


def test_ops_jobs_requires_token(database_url: str, clock: FrozenClock) -> None:
    with make_client(database_url, clock) as (client, _):
        missing = client.get("/ops/jobs")
        assert missing.status_code == 404

    token = "ops-secret-token-value-32chars!!"
    settings = build_settings(database_url=database_url, ops_token=token)
    app = create_app(settings, clock=clock)
    with TestClient(app) as client:
        unauthorized = client.get("/ops/jobs", headers={"X-Ops-Token": "wrong"})
        assert unauthorized.status_code == 401
        ok = client.get("/ops/jobs", headers={"X-Ops-Token": token})
        assert ok.status_code == 200
        body = ok.json()
        assert "counts" in body
        assert "system.ping" in body["registered_job_types"]


def test_handler_transaction_failure_does_not_leave_success(
    session_factory,
    clock: FrozenClock,
) -> None:
    _cancel_active_jobs(session_factory)

    class EmptyPayload(BaseModel):
        model_config = ConfigDict(extra="forbid")

    def explode(job, session, *, clock, settings) -> None:  # type: ignore[no-untyped-def]
        del job, clock, settings
        session.add(Workspace(name=f"partial-{uuid4()}"))
        session.flush()
        raise TransientJobError("boom after flush")

    unregister = register_test_handler(
        "test.txfail",
        payload_model=EmptyPayload,
        handler=explode,
    )
    try:
        with session_factory() as session:
            job = _service(session, clock, job_max_attempts=1).enqueue(
                job_type="test.txfail",
                payload={},
            )
        settings = build_settings(job_batch_size=1, job_max_attempts=1)
        Worker(
            session_factory,
            settings,
            clock=clock,
            worker_id="tx",
            stop_when_idle=True,
            max_cycles=2,
        ).run()
        with session_factory() as session:
            done = JobRepository(session).get(job.id)
            assert done is not None
            assert done.status == JobStatus.FAILED
            # Rolled-back workspace insert must not remain.
            names = list(session.scalars(select(Workspace.name)).all())
            assert all(not str(name).startswith("partial-") for name in names)
    finally:
        unregister()
