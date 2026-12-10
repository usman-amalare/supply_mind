"""Explanation orchestration: cache, fallback, enqueue OpenAI job."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.errors import AppError
from supplymind.core.ids import new_id
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import ExplanationSource
from supplymind.modules.alerts.models import Alert
from supplymind.modules.alerts.repository import AlertRepository
from supplymind.modules.audit.repository import AuditRepository
from supplymind.modules.catalog.repository import CatalogRepository
from supplymind.modules.explanations.builder import build_explanation_request
from supplymind.modules.explanations.constants import SCHEMA_VERSION
from supplymind.modules.explanations.hashing import explanation_input_hash
from supplymind.modules.explanations.models import Explanation
from supplymind.modules.explanations.provider import (
    FallbackExplanationProvider,
    OpenAIExplanationProvider,
    run_provider,
)
from supplymind.modules.explanations.repository import ExplanationRepository
from supplymind.modules.explanations.schemas import (
    ExplanationContent,
    ExplanationGenerateResponse,
    ExplanationRequest,
    ExplanationView,
    ProviderResult,
)
from supplymind.modules.explanations.usage import UsageGate
from supplymind.modules.jobs.service import JobService
from supplymind.modules.risk.models import RiskSnapshot
from supplymind.modules.risk.repository import RiskRepository

_logger = logging.getLogger("supplymind.explanations")
_NOT_FOUND = AppError("not_found", "Resource not found.", status_code=404)


class ExplanationService:
    def __init__(
        self,
        session: Session,
        tenant: TenantContext,
        *,
        clock: Clock,
        settings: Settings,
        actor_id: UUID | None = None,
        request_id: str | None = None,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._clock = clock
        self._settings = settings
        self._actor_id = actor_id
        self._request_id = request_id
        self._repo = ExplanationRepository(session, tenant)
        self._risk = RiskRepository(session, tenant)
        self._catalog = CatalogRepository(session, tenant)
        self._alerts = AlertRepository(session, tenant)
        self._audit = AuditRepository(session)
        self._usage = UsageGate(
            session,
            tenant,
            clock=clock,
            settings=settings,
            actor_id=actor_id,
            request_id=request_id,
            audit=self._audit,
        )

    def get_for_product(self, product_id: UUID) -> ExplanationView:
        snapshot = self._risk.latest_for_product(product_id)
        if snapshot is None:
            raise _NOT_FOUND
        return self._status_for_snapshot(snapshot)

    def get_for_snapshot(self, snapshot_id: UUID) -> ExplanationView:
        snapshot = self._risk.get(snapshot_id)
        if snapshot is None:
            raise _NOT_FOUND
        return self._status_for_snapshot(snapshot)

    def request_generate(
        self,
        *,
        product_id: UUID | None = None,
        snapshot_id: UUID | None = None,
    ) -> ExplanationGenerateResponse:
        snapshot = self._resolve_snapshot(product_id=product_id, snapshot_id=snapshot_id)
        request, input_hash = self._build(snapshot)
        cached = self._repo.get_by_snapshot_hash(snapshot.id, input_hash)
        if cached is not None:
            return ExplanationGenerateResponse(
                explanation=_view(cached, snapshot.product_id, status="ready"),
                status="ready",
                message=None,
                job_id=None,
            )

        if not self._usage.live_ai_allowed() or self._usage.would_exceed():
            if self._usage.live_ai_allowed() and self._usage.would_exceed():
                self._usage.record_blocked()
                reason = "usage_cap_reached"
                message = "AI explanations paused: usage limit reached"
            else:
                reason = "openai_not_configured"
                message = "OpenAI explanations are not configured; using deterministic fallback."
            result = run_provider(FallbackExplanationProvider(reason=reason), request)
            row = self._persist(snapshot, input_hash, request, result)
            self._session.commit()
            self._session.refresh(row)
            return ExplanationGenerateResponse(
                explanation=_view(row, snapshot.product_id, status="ready"),
                status="ready" if reason != "usage_cap_reached" else "unavailable",
                message=message,
                job_id=None,
            )

        job_id = self._enqueue(snapshot.id, input_hash)
        self._session.commit()
        return ExplanationGenerateResponse(
            explanation=None,
            status="generating",
            message="Explanation generation queued.",
            job_id=job_id,
        )

    def generate_now(self, snapshot_id: UUID, *, input_hash: str | None = None) -> Explanation:
        """Worker entry: produce and persist explanation for a snapshot."""
        snapshot = self._risk.get(snapshot_id)
        if snapshot is None:
            raise PermanentMissing("snapshot_not_found")
        request, computed_hash = self._build(snapshot)
        if input_hash is not None and input_hash != computed_hash:
            # Material inputs changed; use current hash.
            pass
        cached = self._repo.get_by_snapshot_hash(snapshot.id, computed_hash)
        if cached is not None:
            return cached

        use_ai = self._usage.live_ai_allowed() and not self._usage.would_exceed()
        if not use_ai:
            if self._usage.live_ai_allowed():
                self._usage.record_blocked()
                reason = "usage_cap_reached"
            else:
                reason = "openai_not_configured"
            result = run_provider(FallbackExplanationProvider(reason=reason), request)
        else:
            result = run_provider(OpenAIExplanationProvider(self._settings), request)
            if result.source == "ai":
                # Re-check after the call with actual tokens before recording.
                if self._usage.would_exceed(
                    prompt_tokens=result.prompt_tokens or 0,
                    completion_tokens=result.completion_tokens or 0,
                    estimated_cost=result.estimated_cost,
                ):
                    self._usage.record_blocked()
                    result = run_provider(
                        FallbackExplanationProvider(reason="usage_cap_reached"),
                        request,
                    )
                else:
                    self._usage.record_success(
                        prompt_tokens=result.prompt_tokens,
                        completion_tokens=result.completion_tokens,
                        estimated_cost=result.estimated_cost,
                    )

        return self._persist(snapshot, computed_hash, request, result)

    def _status_for_snapshot(self, snapshot: RiskSnapshot) -> ExplanationView:
        request, input_hash = self._build(snapshot)
        cached = self._repo.get_by_snapshot_hash(snapshot.id, input_hash)
        if cached is not None:
            return _view(cached, snapshot.product_id, status="ready")
        latest = self._repo.latest_for_snapshot(snapshot.id)
        if latest is not None:
            # Stale relative to current hash — treat as regenerating needed.
            return _view(latest, snapshot.product_id, status="ready")
        from supplymind.modules.explanations.schemas import RecommendedAction

        pending = ExplanationContent(
            summary="Explanation not generated yet.",
            factors=[],
            explanation="Request generation to create an explanation for this snapshot.",
            recommended_action=RecommendedAction(
                action="monitor",
                text="Monitor this product until an explanation is available.",
            ),
            warnings=["explanation_pending"],
        )
        return ExplanationView(
            id=new_id(),
            snapshot_id=snapshot.id,
            product_id=snapshot.product_id,
            input_hash=input_hash,
            schema_version=SCHEMA_VERSION,
            content=pending,
            source="fallback",
            created_at=self._clock.now(),
            status="generating" if self._usage.live_ai_allowed() else "unavailable",
            message=(
                "No cached explanation for the current risk inputs."
                if self._usage.live_ai_allowed()
                else "OpenAI explanations are not configured."
            ),
        )

    def _resolve_snapshot(
        self,
        *,
        product_id: UUID | None,
        snapshot_id: UUID | None,
    ) -> RiskSnapshot:
        if snapshot_id is not None:
            snapshot = self._risk.get(snapshot_id)
            if snapshot is None:
                raise _NOT_FOUND
            if product_id is not None and snapshot.product_id != product_id:
                raise _NOT_FOUND
            return snapshot
        if product_id is None:
            raise AppError(
                "validation_error",
                "product_id or snapshot_id is required.",
                status_code=422,
            )
        snapshot = self._risk.latest_for_product(product_id)
        if snapshot is None:
            raise _NOT_FOUND
        return snapshot

    def _build(self, snapshot: RiskSnapshot) -> tuple[ExplanationRequest, str]:
        product = self._catalog.get_product(snapshot.product_id, include_archived=True)
        if product is None:
            raise _NOT_FOUND
        alerts = list(
            self._session.scalars(
                select(Alert).where(
                    Alert.workspace_id == self._tenant.workspace_id,
                    Alert.product_id == snapshot.product_id,
                )
            )
        )
        request = build_explanation_request(
            snapshot,
            product,
            send_product_names=self._settings.ai_send_product_names,
            alerts=alerts,
        )
        return request, explanation_input_hash(request)

    def _persist(
        self,
        snapshot: RiskSnapshot,
        input_hash: str,
        request: ExplanationRequest,
        result: ProviderResult,
    ) -> Explanation:
        existing = self._repo.get_by_snapshot_hash(snapshot.id, input_hash)
        if existing is not None:
            return existing
        row = Explanation(
            id=new_id(),
            snapshot_id=snapshot.id,
            input_hash=input_hash,
            schema_version=request.schema_version,
            content=result.content.model_dump(mode="json"),
            source=(ExplanationSource.AI if result.source == "ai" else ExplanationSource.FALLBACK),
            provider=result.provider,
            model=result.model,
            prompt_tokens=result.prompt_tokens,
            completion_tokens=result.completion_tokens,
            estimated_cost=result.estimated_cost,
        )
        try:
            with self._session.begin_nested():
                self._repo.add(row)
                self._session.flush()
        except IntegrityError:
            existing = self._repo.get_by_snapshot_hash(snapshot.id, input_hash)
            if existing is None:
                raise
            return existing
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=str(self._actor_id) if self._actor_id else "system:explanations",
            action="explanation_created",
            entity_type="explanation",
            entity_id=row.id,
            before=None,
            after={
                "snapshot_id": str(snapshot.id),
                "source": row.source.value,
                "input_hash": input_hash,
                "fallback_reason": result.fallback_reason,
            },
            request_id=self._request_id,
        )
        return row

    def _enqueue(self, snapshot_id: UUID, input_hash: str) -> UUID | None:
        jobs = JobService(self._session, clock=self._clock, settings=self._settings)
        dedupe = f"{self._tenant.workspace_id}:explanation:{snapshot_id}:{input_hash}"
        try:
            job = jobs.enqueue(
                job_type="explanation.generate",
                payload={"snapshot_id": str(snapshot_id), "input_hash": input_hash},
                workspace_id=self._tenant.workspace_id,
                dedupe_key=dedupe,
                request_id=self._request_id,
            )
            return job.id
        except AppError as exc:
            if exc.code == "duplicate_job":
                return None
            _logger.warning("explanation enqueue failed code=%s", exc.code)
            raise


class PermanentMissing(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _view(
    row: Explanation,
    product_id: UUID,
    *,
    status: str,
    message: str | None = None,
) -> ExplanationView:
    content = ExplanationContent.model_validate(row.content)
    return ExplanationView(
        id=row.id,
        snapshot_id=row.snapshot_id,
        product_id=product_id,
        input_hash=row.input_hash,
        schema_version=row.schema_version,
        content=content,
        source=row.source.value,
        provider=row.provider,
        model=row.model,
        prompt_tokens=row.prompt_tokens,
        completion_tokens=row.completion_tokens,
        estimated_cost=row.estimated_cost,
        created_at=row.created_at,
        status=status,  # type: ignore[arg-type]
        message=message,
    )
