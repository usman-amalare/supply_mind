"""FX signal routes (global observations; auth required)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from supplymind.api.deps import Auth, Db, current_request_id, require_csrf
from supplymind.api.schemas import error_responses
from supplymind.modules.signals.fx_service import FxService
from supplymind.modules.signals.schemas import FxManualCreate, FxRefreshView, FxStatusView

router = APIRouter(dependencies=[Depends(require_csrf)])


def _service(request: Request, auth: Auth, db: Db) -> FxService:
    return FxService(
        db,
        clock=request.app.state.clock,
        settings=request.app.state.settings,
        actor_id=auth.user_id,
        workspace_id=auth.workspace_id,
        request_id=current_request_id(request),
    )


@router.get(
    "/fx/status",
    response_model=FxStatusView,
    responses=error_responses(401, 403),
)
def fx_status(request: Request, auth: Auth, db: Db) -> FxStatusView:
    raw = _service(request, auth, db).latest_status()
    return FxStatusView.model_validate(raw)


@router.post(
    "/fx/manual",
    response_model=FxStatusView,
    responses=error_responses(401, 403, 422),
)
def fx_manual_enter(
    body: FxManualCreate,
    request: Request,
    auth: Auth,
    db: Db,
) -> FxStatusView:
    service = _service(request, auth, db)
    service.manual_enter(
        rate=body.rate,
        observed_on=body.observed_on,
        rate_type=body.rate_type,
        note=body.note,
    )
    return FxStatusView.model_validate(service.latest_status(rate_type=body.rate_type))


@router.post(
    "/fx/refresh",
    response_model=FxRefreshView,
    responses=error_responses(401, 403, 500),
)
def fx_refresh(request: Request, auth: Auth, db: Db) -> FxRefreshView:
    raw = _service(request, auth, db).refresh()
    latest = raw.get("latest")
    assert isinstance(latest, dict)
    return FxRefreshView(
        refreshed=bool(raw.get("refreshed")),
        provider=str(raw.get("provider")),
        kept_last_good=(None if "kept_last_good" not in raw else bool(raw.get("kept_last_good"))),
        created=None if "created" not in raw else bool(raw.get("created")),
        message=None if raw.get("message") is None else str(raw.get("message")),
        latest=FxStatusView.model_validate(latest),
    )
