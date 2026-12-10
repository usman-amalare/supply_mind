"""Tenant-scoped audit log reads."""

from __future__ import annotations

from sqlalchemy.orm import Session

from supplymind.core.pagination import Page
from supplymind.core.tenancy import TenantContext
from supplymind.modules.audit.models import AuditLog
from supplymind.modules.audit.repository import AuditRepository
from supplymind.modules.audit.schemas import AuditLogView


class AuditService:
    def __init__(self, session: Session, tenant: TenantContext) -> None:
        self._repo = AuditRepository(session)
        self._tenant = tenant

    def list_logs(
        self,
        *,
        page: int,
        page_size: int,
        action: str | None = None,
        entity_type: str | None = None,
    ) -> Page[AuditLogView]:
        rows, total = self._repo.list_for_workspace(
            self._tenant.workspace_id,
            page=page,
            page_size=page_size,
            action=action,
            entity_type=entity_type,
        )
        return Page(
            items=[_view(row) for row in rows],
            page=page,
            page_size=page_size,
            total=total,
        )


def _view(row: AuditLog) -> AuditLogView:
    return AuditLogView(
        id=row.id,
        action=row.action,
        entity_type=row.entity_type,
        entity_id=row.entity_id,
        actor=row.actor,
        before=row.before,
        after=row.after,
        request_id=row.request_id,
        created_at=row.created_at,
    )
