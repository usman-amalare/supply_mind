"""Product risk assessment routes."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from supplymind.api.deps import Auth, Db, current_request_id, require_csrf
from supplymind.api.schemas import error_responses
from supplymind.core.pagination import Page
from supplymind.modules.risk.schemas import RiskRecalculateResponse, RiskSnapshotView
from supplymind.modules.risk.service import RiskService

router = APIRouter(dependencies=[Depends(require_csrf)])


def _service(request: Request, auth: Auth, db: Db) -> RiskService:
    return RiskService(
        db,
        auth.tenant,
        clock=request.app.state.clock,
        settings=request.app.state.settings,
        request_id=current_request_id(request),
    )


@router.get(
    "/risk-snapshots",
    response_model=Page[RiskSnapshotView],
    responses=error_responses(401, 403, 422),
)
def list_latest_risk_snapshots(
    request: Request,
    auth: Auth,
    db: Db,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[RiskSnapshotView]:
    return _service(request, auth, db).list_latest(page=page, page_size=page_size)


@router.get(
    "/products/{product_id}/risk",
    response_model=RiskSnapshotView,
    responses=error_responses(401, 403, 404),
)
def get_latest_product_risk(
    product_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> RiskSnapshotView:
    return _service(request, auth, db).latest(product_id)


@router.get(
    "/products/{product_id}/risk/history",
    response_model=Page[RiskSnapshotView],
    responses=error_responses(401, 403, 404, 422),
)
def list_product_risk_history(
    product_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[RiskSnapshotView]:
    return _service(request, auth, db).history(product_id, page=page, page_size=page_size)


@router.post(
    "/products/{product_id}/risk/recalculate",
    response_model=RiskRecalculateResponse,
    responses=error_responses(401, 403, 404, 409, 422),
)
def recalculate_product_risk(
    product_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> RiskRecalculateResponse:
    return _service(request, auth, db).recalculate(product_id)
