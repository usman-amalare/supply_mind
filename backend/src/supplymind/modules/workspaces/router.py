"""Current workspace routes. The workspace id is not a parameter."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from supplymind.api.deps import Auth, Db, current_request_id, require_csrf
from supplymind.api.schemas import error_responses
from supplymind.modules.identity.schemas import WorkspaceView
from supplymind.modules.notifications.schemas import (
    RecipientVerificationConfirm,
    RecipientVerificationRequest,
)
from supplymind.modules.notifications.verification import RecipientVerificationService
from supplymind.modules.workspaces.schemas import (
    WorkspacePatch,
    WorkspaceSettingsPatch,
    WorkspaceSettingsView,
)
from supplymind.modules.workspaces.service import WorkspaceService

router = APIRouter(dependencies=[Depends(require_csrf)])


def _service(request: Request, auth: Auth, db: Db) -> WorkspaceService:
    return WorkspaceService(
        db,
        auth.tenant,
        actor_id=auth.user_id,
        request_id=current_request_id(request),
    )


def _verification(request: Request, auth: Auth, db: Db) -> RecipientVerificationService:
    return RecipientVerificationService(
        db,
        auth.tenant,
        clock=request.app.state.clock,
        settings=request.app.state.settings,
        actor_id=auth.user_id,
        request_id=current_request_id(request),
    )


@router.get("/workspace", response_model=WorkspaceView, responses=error_responses(401, 403, 404))
def read_workspace(request: Request, auth: Auth, db: Db) -> WorkspaceView:
    return _service(request, auth, db).get_workspace()


@router.patch(
    "/workspace",
    response_model=WorkspaceView,
    responses=error_responses(401, 403, 404, 422),
)
def update_workspace(
    body: WorkspacePatch,
    request: Request,
    auth: Auth,
    db: Db,
) -> WorkspaceView:
    return _service(request, auth, db).update_workspace(body)


@router.get(
    "/workspace/settings",
    response_model=WorkspaceSettingsView,
    responses=error_responses(401, 403, 404),
)
def read_workspace_settings(
    request: Request,
    auth: Auth,
    db: Db,
) -> WorkspaceSettingsView:
    return _service(request, auth, db).get_settings()


@router.patch(
    "/workspace/settings",
    response_model=WorkspaceSettingsView,
    responses=error_responses(401, 403, 404, 422),
)
def update_workspace_settings(
    body: WorkspaceSettingsPatch,
    request: Request,
    auth: Auth,
    db: Db,
) -> WorkspaceSettingsView:
    return _service(request, auth, db).update_settings(body)


@router.post(
    "/workspace/notification-recipients/verification-requests",
    status_code=204,
    response_model=None,
    responses=error_responses(401, 403, 404, 422),
)
def request_recipient_verification(
    body: RecipientVerificationRequest,
    request: Request,
    auth: Auth,
    db: Db,
) -> Response:
    _verification(request, auth, db).request_verification(body.email)
    return Response(status_code=204)


@router.post(
    "/workspace/notification-recipients/verifications",
    status_code=204,
    response_model=None,
    responses=error_responses(400, 401, 403, 422),
)
def confirm_recipient_verification(
    body: RecipientVerificationConfirm,
    request: Request,
    auth: Auth,
    db: Db,
) -> Response:
    _verification(request, auth, db).confirm_verification(
        email=body.email,
        token=body.token.get_secret_value(),
    )
    return Response(status_code=204)
