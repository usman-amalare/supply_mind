"""Guided onboarding progression for the owner workspace."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.core.errors import AppError
from supplymind.core.tenancy import TenantContext
from supplymind.db.enums import OnboardingStep
from supplymind.modules.audit.repository import AuditRepository
from supplymind.modules.catalog.repository import CatalogRepository
from supplymind.modules.onboarding.schemas import OnboardingChecklist, OnboardingStatus
from supplymind.modules.workspaces.models import Workspace
from supplymind.modules.workspaces.repository import WorkspaceRepository
from supplymind.modules.workspaces.service import _read_risk_factors

_STEP_ORDER: tuple[OnboardingStep, ...] = (
    OnboardingStep.COMPANY,
    OnboardingStep.VENDORS,
    OnboardingStep.PRODUCTS,
    OnboardingStep.SALES_HISTORY,
    OnboardingStep.RISK_FACTORS,
    OnboardingStep.FINISH,
)

_NOT_FOUND = AppError("not_found", "Resource not found.", status_code=404)


class OnboardingService:
    def __init__(
        self,
        session: Session,
        tenant: TenantContext,
        *,
        actor_id: UUID,
        request_id: str | None,
        clock: Clock,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._repo = WorkspaceRepository(session, tenant)
        self._catalog = CatalogRepository(session, tenant)
        self._audit = AuditRepository(session)
        self._actor_id = actor_id
        self._request_id = request_id
        self._clock = clock

    def status(self) -> OnboardingStatus:
        workspace = self._require_workspace()
        settings = self._repo.get_settings()
        if settings is None:
            raise _NOT_FOUND
        factors = _read_risk_factors(settings.enabled_risk_factors)
        checklist = OnboardingChecklist(
            company_profile_complete=_company_complete(workspace),
            active_vendor_count=self._catalog.count_active_vendors(),
            active_product_with_primary_count=self._catalog.count_active_products_with_primary(),
            enabled_risk_factors=factors,
        )
        blockers = _blockers(workspace.onboarding_step, checklist)
        next_step = _next_step(workspace.onboarding_step)
        can_advance = (
            workspace.onboarding_completed_at is None and next_step is not None and not blockers
        )
        return OnboardingStatus(
            step=workspace.onboarding_step,
            completed_at=workspace.onboarding_completed_at,
            next_step=next_step,
            can_advance=can_advance,
            blocking_reasons=blockers,
            checklist=checklist,
        )

    def advance(self) -> OnboardingStatus:
        workspace = self._require_workspace()
        if workspace.onboarding_completed_at is not None:
            raise AppError(
                "onboarding_completed",
                "Onboarding is already complete.",
                status_code=409,
            )
        current = workspace.onboarding_step
        if current == OnboardingStep.FINISH:
            raise AppError(
                "onboarding_completed",
                "Onboarding is already complete.",
                status_code=409,
            )
        status = self.status()
        if status.blocking_reasons:
            raise AppError(
                "onboarding_incomplete",
                "The current onboarding step is not complete.",
                status_code=409,
                details={"blocking_reasons": status.blocking_reasons},
            )
        destination = status.next_step
        if destination is None:
            raise AppError(
                "onboarding_incomplete",
                "The current onboarding step is not complete.",
                status_code=409,
            )
        completed_at = self._clock.now() if destination == OnboardingStep.FINISH else None
        previous = current.value
        updated = self._repo.set_onboarding(step=destination, completed_at=completed_at)
        if updated is None:
            raise _NOT_FOUND
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=str(self._actor_id),
            action="onboarding_advanced",
            entity_type="workspace",
            entity_id=workspace.id,
            before={"onboarding_step": previous},
            after={
                "onboarding_step": destination.value,
                "onboarding_completed_at": completed_at.isoformat() if completed_at else None,
            },
            request_id=self._request_id,
        )
        self._session.commit()
        return self.status()

    def _require_workspace(self) -> Workspace:
        workspace = self._repo.get_workspace()
        if workspace is None:
            raise _NOT_FOUND
        return workspace


def _company_complete(workspace: Workspace) -> bool:
    return bool(
        workspace.name.strip()
        and workspace.industry
        and workspace.industry.strip()
        and workspace.size_band
        and workspace.size_band.strip()
    )


def _next_step(current: OnboardingStep) -> OnboardingStep | None:
    try:
        index = _STEP_ORDER.index(current)
    except ValueError:
        return None
    if index >= len(_STEP_ORDER) - 1:
        return None
    return _STEP_ORDER[index + 1]


def _blockers(step: OnboardingStep, checklist: OnboardingChecklist) -> list[str]:
    if step == OnboardingStep.COMPANY and not checklist.company_profile_complete:
        return ["company_profile_incomplete"]
    if step == OnboardingStep.VENDORS and checklist.active_vendor_count < 1:
        return ["vendor_required"]
    if step == OnboardingStep.PRODUCTS and checklist.active_product_with_primary_count < 1:
        return ["product_with_primary_vendor_required"]
    # sales_history is optional; risk_factors may be an empty selection (D-020).
    return []
