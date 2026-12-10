"""Alert list and lifecycle mutation routes."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from supplymind.api.deps import Auth, Db, current_request_id, require_csrf
from supplymind.api.schemas import error_responses
from supplymind.core.pagination import Page
from supplymind.db.enums import AlertStatus, AlertType
from supplymind.modules.alerts.schemas import AlertView
from supplymind.modules.alerts.service import AlertService

router = APIRouter(dependencies=[Depends(require_csrf)])


def _service(request: Request, auth: Auth, db: Db) -> AlertService:
    return AlertService(
        db,
        auth.tenant,
        clock=request.app.state.clock,
        actor_id=auth.user_id,
        request_id=current_request_id(request),
    )


@router.get(
    "/alerts",
    response_model=Page[AlertView],
    responses=error_responses(401, 403, 422),
)
def list_alerts(
    request: Request,
    auth: Auth,
    db: Db,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Annotated[AlertStatus | None, Query()] = None,
    product_id: Annotated[UUID | None, Query()] = None,
    alert_type: Annotated[AlertType | None, Query()] = None,
) -> Page[AlertView]:
    return _service(request, auth, db).list_alerts(
        page=page,
        page_size=page_size,
        status=status,
        product_id=product_id,
        alert_type=alert_type,
    )


@router.get(
    "/alerts/{alert_id}",
    response_model=AlertView,
    responses=error_responses(401, 403, 404),
)
def get_alert(
    alert_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> AlertView:
    return _service(request, auth, db).get(alert_id)


@router.post(
    "/alerts/{alert_id}/acknowledge",
    response_model=AlertView,
    responses=error_responses(401, 403, 404, 409),
)
def acknowledge_alert(
    alert_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> AlertView:
    return _service(request, auth, db).acknowledge(alert_id)


@router.post(
    "/alerts/{alert_id}/resolve",
    response_model=AlertView,
    responses=error_responses(401, 403, 404, 409),
)
def resolve_alert(
    alert_id: UUID,
    request: Request,
    auth: Auth,
    db: Db,
) -> AlertView:
    return _service(request, auth, db).resolve(alert_id)
