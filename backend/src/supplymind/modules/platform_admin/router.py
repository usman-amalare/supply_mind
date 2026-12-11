"""Platform administration HTTP API. Session + is_platform_admin; no ops token."""

from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response

from supplymind.api.cookies import clear_session_cookie
from supplymind.api.deps import (
    Db,
    PlatformAdmin,
    current_request_id,
    require_platform_csrf,
)
from supplymind.modules.identity.schemas import CsrfResponse
from supplymind.modules.identity.service import IdentityService
from supplymind.modules.platform_admin.schemas import (
    PlatformAdminMe,
    PlatformAiUsagePage,
    PlatformAuditPage,
    PlatformHealth,
    PlatformJobSummary,
    PlatformOverview,
    PlatformSettingsView,
    PlatformUserDetail,
    PlatformUserPage,
    PlatformWorkspaceDetail,
    PlatformWorkspacePage,
    ReasonBody,
)
from supplymind.modules.platform_admin.service import PlatformAdminService

router = APIRouter(
    prefix="/platform-admin",
    tags=["platform-admin"],
    dependencies=[Depends(require_platform_csrf)],
)


def _service(request: Request, db: Db) -> PlatformAdminService:
    return PlatformAdminService(
        db,
        request.app.state.settings,
        request.app.state.clock,
        request_id=current_request_id(request),
    )


@router.get("/me", response_model=PlatformAdminMe)
def platform_me(admin: PlatformAdmin, request: Request, db: Db) -> PlatformAdminMe:
    return _service(request, db).me(admin)


@router.get("/csrf", response_model=CsrfResponse)
def platform_csrf(admin: PlatformAdmin, request: Request, db: Db) -> CsrfResponse:
    """Rotate CSRF without requiring workspace membership (unlike /auth/csrf)."""
    token = IdentityService(db, request.app.state.clock, request.app.state.settings).rotate_csrf(
        admin.session_id
    )
    return CsrfResponse(csrf_token=token)


@router.post("/logout", status_code=204, response_model=None)
def platform_logout(admin: PlatformAdmin, request: Request, db: Db) -> Response:
    """Revoke session without requiring an active workspace membership."""
    IdentityService(db, request.app.state.clock, request.app.state.settings).logout(
        session_id=admin.session_id,
        user_id=admin.user_id,
        workspace_id=None,
        request_id=current_request_id(request),
    )
    outgoing = Response(status_code=204)
    clear_session_cookie(outgoing, request.app.state.settings)
    return outgoing


@router.get("/overview", response_model=PlatformOverview)
def platform_overview(admin: PlatformAdmin, request: Request, db: Db) -> PlatformOverview:
    del admin
    return _service(request, db).overview()


@router.get("/workspaces", response_model=PlatformWorkspacePage)
def list_workspaces(
    admin: PlatformAdmin,
    request: Request,
    db: Db,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = None,
    status: Literal["active", "suspended"] | None = None,
) -> PlatformWorkspacePage:
    del admin
    return _service(request, db).list_workspaces(
        page=page, page_size=page_size, q=q, status=status
    )


@router.get("/workspaces/{workspace_id}", response_model=PlatformWorkspaceDetail)
def get_workspace(
    workspace_id: UUID, admin: PlatformAdmin, request: Request, db: Db
) -> PlatformWorkspaceDetail:
    del admin
    return _service(request, db).get_workspace(workspace_id)


@router.post("/workspaces/{workspace_id}/suspend", response_model=PlatformWorkspaceDetail)
def suspend_workspace(
    workspace_id: UUID,
    body: ReasonBody,
    admin: PlatformAdmin,
    request: Request,
    db: Db,
) -> PlatformWorkspaceDetail:
    return _service(request, db).suspend_workspace(admin, workspace_id, body.reason)


@router.post("/workspaces/{workspace_id}/reactivate", response_model=PlatformWorkspaceDetail)
def reactivate_workspace(
    workspace_id: UUID,
    body: ReasonBody,
    admin: PlatformAdmin,
    request: Request,
    db: Db,
) -> PlatformWorkspaceDetail:
    return _service(request, db).reactivate_workspace(admin, workspace_id, body.reason)


@router.get("/users", response_model=PlatformUserPage)
def list_users(
    admin: PlatformAdmin,
    request: Request,
    db: Db,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = None,
    active: bool | None = None,
) -> PlatformUserPage:
    del admin
    return _service(request, db).list_users(page=page, page_size=page_size, q=q, active=active)


@router.get("/users/{user_id}", response_model=PlatformUserDetail)
def get_user(user_id: UUID, admin: PlatformAdmin, request: Request, db: Db) -> PlatformUserDetail:
    del admin
    return _service(request, db).get_user(user_id)


@router.post("/users/{user_id}/suspend", response_model=PlatformUserDetail)
def suspend_user(
    user_id: UUID, body: ReasonBody, admin: PlatformAdmin, request: Request, db: Db
) -> PlatformUserDetail:
    return _service(request, db).suspend_user(admin, user_id, body.reason)


@router.post("/users/{user_id}/reactivate", response_model=PlatformUserDetail)
def reactivate_user(
    user_id: UUID, body: ReasonBody, admin: PlatformAdmin, request: Request, db: Db
) -> PlatformUserDetail:
    return _service(request, db).reactivate_user(admin, user_id, body.reason)


@router.post("/users/{user_id}/revoke-sessions", response_model=PlatformUserDetail)
def revoke_sessions(
    user_id: UUID, body: ReasonBody, admin: PlatformAdmin, request: Request, db: Db
) -> PlatformUserDetail:
    return _service(request, db).revoke_sessions(admin, user_id, body.reason)


@router.get("/ai-usage", response_model=PlatformAiUsagePage)
def list_ai_usage(
    admin: PlatformAdmin,
    request: Request,
    db: Db,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    period: date | None = None,
    workspace_id: UUID | None = None,
) -> PlatformAiUsagePage:
    del admin
    return _service(request, db).list_ai_usage(
        page=page, page_size=page_size, period=period, workspace_id=workspace_id
    )


@router.get("/jobs/summary", response_model=PlatformJobSummary)
def jobs_summary(admin: PlatformAdmin, request: Request, db: Db) -> PlatformJobSummary:
    del admin
    return _service(request, db).job_summary()


@router.get("/health", response_model=PlatformHealth)
def platform_health(admin: PlatformAdmin, request: Request, db: Db) -> PlatformHealth:
    del admin
    return _service(request, db).health()


@router.get("/audit-logs", response_model=PlatformAuditPage)
def list_audit(
    admin: PlatformAdmin,
    request: Request,
    db: Db,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    action: str | None = None,
    entity_type: str | None = None,
) -> PlatformAuditPage:
    del admin
    return _service(request, db).list_audit(
        page=page, page_size=page_size, action=action, entity_type=entity_type
    )


@router.get("/settings", response_model=PlatformSettingsView)
def platform_settings(admin: PlatformAdmin, request: Request, db: Db) -> PlatformSettingsView:
    del admin
    return _service(request, db).settings()
