"""Registered job handlers. Only allowlisted types can be enqueued or executed."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.tenancy import TenantContext
from supplymind.modules.jobs.errors import PermanentJobError
from supplymind.modules.jobs.models import Job


class JobHandler(Protocol):
    def __call__(self, job: Job, session: Session, *, clock: Clock, settings: Settings) -> None: ...


@dataclass(frozen=True, slots=True)
class JobTypeSpec:
    name: str
    payload_model: type[BaseModel]
    handler: JobHandler
    requires_workspace: bool = False


class PingPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str | None = None


def _handle_ping(
    job: Job,
    session: Session,
    *,
    clock: Clock,
    settings: Settings,
) -> None:
    del session, clock, settings
    PingPayload.model_validate(job.payload)


class RiskRecalculateProductPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: str


def _handle_risk_recalculate_product(
    job: Job,
    session: Session,
    *,
    clock: Clock,
    settings: Settings,
) -> None:
    from uuid import UUID

    from supplymind.modules.risk.service import RiskService

    if job.workspace_id is None:
        raise PermanentJobError("risk.recalculate_product requires workspace_id")
    payload = RiskRecalculateProductPayload.model_validate(job.payload)
    try:
        product_id = UUID(payload.product_id)
    except ValueError as exc:
        raise PermanentJobError("Invalid product_id") from exc
    RiskService(
        session,
        TenantContext(job.workspace_id),
        clock=clock,
        settings=settings,
        request_id=job.request_id,
    ).recalculate(product_id)


class FxRefreshPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _handle_fx_refresh(
    job: Job,
    session: Session,
    *,
    clock: Clock,
    settings: Settings,
) -> None:
    from supplymind.modules.signals.fx_service import FxService

    del job
    FxService(session, clock=clock, settings=settings).refresh()


class ExplanationGeneratePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    snapshot_id: str
    input_hash: str | None = None


def _handle_explanation_generate(
    job: Job,
    session: Session,
    *,
    clock: Clock,
    settings: Settings,
) -> None:
    from uuid import UUID

    from supplymind.modules.explanations.service import ExplanationService, PermanentMissing

    if job.workspace_id is None:
        raise PermanentJobError("explanation.generate requires workspace_id")
    payload = ExplanationGeneratePayload.model_validate(job.payload)
    try:
        snapshot_id = UUID(payload.snapshot_id)
    except ValueError as exc:
        raise PermanentJobError("Invalid snapshot_id") from exc
    try:
        ExplanationService(
            session,
            TenantContext(job.workspace_id),
            clock=clock,
            settings=settings,
            request_id=job.request_id,
        ).generate_now(snapshot_id, input_hash=payload.input_hash)
    except PermanentMissing as exc:
        raise PermanentJobError(exc.code) from exc


class NotificationDeliverPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notification_id: str


def _handle_notification_deliver(
    job: Job,
    session: Session,
    *,
    clock: Clock,
    settings: Settings,
) -> None:
    from uuid import UUID

    from supplymind.modules.notifications.delivery import NotificationDeliveryService

    if job.workspace_id is None:
        raise PermanentJobError("notification.deliver requires workspace_id")
    payload = NotificationDeliverPayload.model_validate(job.payload)
    try:
        notification_id = UUID(payload.notification_id)
    except ValueError as exc:
        raise PermanentJobError("Invalid notification_id") from exc
    NotificationDeliveryService(
        session,
        TenantContext(job.workspace_id),
        clock=clock,
        settings=settings,
        request_id=job.request_id,
    ).deliver(notification_id)


_REGISTRY: dict[str, JobTypeSpec] = {}


def register_job_type(spec: JobTypeSpec) -> None:
    if spec.name in _REGISTRY:
        raise ValueError(f"job type already registered: {spec.name}")
    _REGISTRY[spec.name] = spec


def registered_job_types() -> frozenset[str]:
    return frozenset(_REGISTRY)


def get_job_type(name: str) -> JobTypeSpec | None:
    return _REGISTRY.get(name)


def validate_payload(job_type: str, payload: dict[str, object]) -> dict[str, object]:
    spec = _REGISTRY.get(job_type)
    if spec is None:
        raise PermanentJobError(f"Unknown job type: {job_type}")
    try:
        parsed = spec.payload_model.model_validate(payload)
    except ValidationError as exc:
        raise PermanentJobError(f"Invalid payload for {job_type}") from exc
    data = parsed.model_dump(mode="json")
    if not isinstance(data, dict):
        raise PermanentJobError(f"Invalid payload for {job_type}")
    return data


def dispatch(
    job: Job,
    session: Session,
    *,
    clock: Clock,
    settings: Settings,
) -> None:
    spec = _REGISTRY.get(job.job_type)
    if spec is None:
        raise PermanentJobError(f"Unknown job type: {job.job_type}")
    if spec.requires_workspace and job.workspace_id is None:
        raise PermanentJobError(f"Job type {job.job_type} requires workspace_id")
    try:
        spec.payload_model.model_validate(job.payload)
    except ValidationError as exc:
        raise PermanentJobError(f"Invalid payload for {job.job_type}") from exc
    spec.handler(job, session, clock=clock, settings=settings)


def _ensure_builtins() -> None:
    if "system.ping" not in _REGISTRY:
        register_job_type(
            JobTypeSpec(
                name="system.ping",
                payload_model=PingPayload,
                handler=_handle_ping,
                requires_workspace=False,
            )
        )
    if "risk.recalculate_product" not in _REGISTRY:
        register_job_type(
            JobTypeSpec(
                name="risk.recalculate_product",
                payload_model=RiskRecalculateProductPayload,
                handler=_handle_risk_recalculate_product,
                requires_workspace=True,
            )
        )
    if "fx.refresh" not in _REGISTRY:
        register_job_type(
            JobTypeSpec(
                name="fx.refresh",
                payload_model=FxRefreshPayload,
                handler=_handle_fx_refresh,
                requires_workspace=False,
            )
        )
    if "explanation.generate" not in _REGISTRY:
        register_job_type(
            JobTypeSpec(
                name="explanation.generate",
                payload_model=ExplanationGeneratePayload,
                handler=_handle_explanation_generate,
                requires_workspace=True,
            )
        )
    if "notification.deliver" not in _REGISTRY:
        register_job_type(
            JobTypeSpec(
                name="notification.deliver",
                payload_model=NotificationDeliverPayload,
                handler=_handle_notification_deliver,
                requires_workspace=True,
            )
        )


_ensure_builtins()


def register_test_handler(
    name: str,
    *,
    payload_model: type[BaseModel],
    handler: JobHandler,
    requires_workspace: bool = False,
) -> Callable[[], None]:
    """Register a handler for tests. Returns an unregister callback."""

    register_job_type(
        JobTypeSpec(
            name=name,
            payload_model=payload_model,
            handler=handler,
            requires_workspace=requires_workspace,
        )
    )

    def unregister() -> None:
        _REGISTRY.pop(name, None)

    return unregister
