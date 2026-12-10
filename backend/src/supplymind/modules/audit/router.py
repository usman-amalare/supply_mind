"""Tenant-scoped audit log read API."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request

from supplymind.api.deps import Auth, Db, require_csrf
from supplymind.api.schemas import error_responses
from supplymind.core.pagination import Page
from supplymind.modules.audit.schemas import AuditLogView
from supplymind.modules.audit.service import AuditService

router = APIRouter(dependencies=[Depends(require_csrf)])


@router.get(
    "/audit-logs",
    response_model=Page[AuditLogView],
    responses=error_responses(401, 403, 422),
)
def list_audit_logs(
    request: Request,
    auth: Auth,
    db: Db,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    action: Annotated[str | None, Query(max_length=64)] = None,
    entity_type: Annotated[str | None, Query(max_length=64)] = None,
) -> Page[AuditLogView]:
    del request
    return AuditService(db, auth.tenant).list_logs(
        page=page,
        page_size=page_size,
        action=action,
        entity_type=entity_type,
    )
