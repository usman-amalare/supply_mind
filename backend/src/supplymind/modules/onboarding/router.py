"""Onboarding status and advance routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from supplymind.api.deps import Auth, Db, current_request_id, require_csrf
from supplymind.api.schemas import error_responses
from supplymind.modules.onboarding.schemas import OnboardingStatus
from supplymind.modules.onboarding.service import OnboardingService

router = APIRouter(dependencies=[Depends(require_csrf)])


def _service(request: Request, auth: Auth, db: Db) -> OnboardingService:
    return OnboardingService(
        db,
        auth.tenant,
        actor_id=auth.user_id,
        request_id=current_request_id(request),
        clock=request.app.state.clock,
    )


@router.get(
    "/onboarding",
    response_model=OnboardingStatus,
    responses=error_responses(401, 403, 404),
)
def read_onboarding(request: Request, auth: Auth, db: Db) -> OnboardingStatus:
    return _service(request, auth, db).status()


@router.post(
    "/onboarding/advance",
    response_model=OnboardingStatus,
    responses=error_responses(401, 403, 404, 409, 422),
)
def advance_onboarding(request: Request, auth: Auth, db: Db) -> OnboardingStatus:
    return _service(request, auth, db).advance()
