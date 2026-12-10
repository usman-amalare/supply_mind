"""Explanation retrieval and generation routes."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Request

from supplymind.api.deps import (
    Auth,
    Db,
    current_request_id,
    limit_explanation_generate,
    require_csrf,
)
from supplymind.api.schemas import error_responses
from supplymind.modules.explanations.schemas import (
    ExplanationGenerateResponse,
    ExplanationView,
)
from supplymind.modules.explanations.service import ExplanationService
from supplymind.modules.explanations.usage import UsageGate
from supplymind.modules.explanations.usage_schemas import AiUsageView

router = APIRouter(dependencies=[Depends(require_csrf)])


def _service(request: Request, auth: Auth, db: Db) -> ExplanationService:
    return ExplanationService(
        db,
        auth.tenant,
        clock=request.app.state.clock,
        settings=request.app.state.settings,
        actor_id=auth.user_id,
        request_id=current_request_id(request),
    )


@router.get(
    "/ai-usage",
    response_model=AiUsageView,
    responses=error_responses(401, 403),
)
def get_ai_usage(request: Request, auth: Auth, db: Db) -> AiUsageView:
    return UsageGate(
        db,
        auth.tenant,
        clock=request.app.state.clock,
        settings=request.app.state.settings,
        actor_id=auth.user_id,
        request_id=current_request_id(request),
    ).current_usage()


@router.get(
    "/products/{product_id}/explanation",
    response_model=ExplanationView,
    responses=error_responses(401, 403, 404),
)
def get_product_explanation(
    product_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> ExplanationView:
    return _service(request, auth, db).get_for_product(product_id)


@router.post(
    "/products/{product_id}/explanation/generate",
    response_model=ExplanationGenerateResponse,
    responses=error_responses(401, 403, 404, 409, 422, 429),
    dependencies=[Depends(limit_explanation_generate)],
)
def generate_product_explanation(
    product_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> ExplanationGenerateResponse:
    return _service(request, auth, db).request_generate(product_id=product_id)


@router.get(
    "/risk-snapshots/{snapshot_id}/explanation",
    response_model=ExplanationView,
    responses=error_responses(401, 403, 404),
)
def get_snapshot_explanation(
    snapshot_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> ExplanationView:
    return _service(request, auth, db).get_for_snapshot(snapshot_id)


@router.post(
    "/risk-snapshots/{snapshot_id}/explanation/generate",
    response_model=ExplanationGenerateResponse,
    responses=error_responses(401, 403, 404, 409, 422, 429),
    dependencies=[Depends(limit_explanation_generate)],
)
def generate_snapshot_explanation(
    snapshot_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> ExplanationGenerateResponse:
    return _service(request, auth, db).request_generate(snapshot_id=snapshot_id)
