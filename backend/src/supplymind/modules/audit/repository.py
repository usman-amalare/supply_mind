"""Append-only audit writes and tenant-scoped reads.

Account events may have a null workspace id (D-006). This repository has no
update or delete methods. It does not accept a client-supplied tenant: callers
pass the workspace id resolved from the session, or None when there is no
workspace. Tenant reads always filter by the authenticated workspace id.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from supplymind.modules.audit.models import AuditLog

JsonObject = dict[str, object]


class AuditRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(
        self,
        *,
        workspace_id: UUID | None,
        actor: str | None,
        action: str,
        entity_type: str,
        entity_id: UUID | None,
        before: JsonObject | None,
        after: JsonObject | None,
        request_id: str | None,
    ) -> None:
        self._session.add(
            AuditLog(
                workspace_id=workspace_id,
                actor=actor,
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                before=before,
                after=after,
                request_id=request_id,
            )
        )

    def list_for_workspace(
        self,
        workspace_id: UUID,
        *,
        page: int,
        page_size: int,
        action: str | None = None,
        entity_type: str | None = None,
    ) -> tuple[list[AuditLog], int]:
        filters = [AuditLog.workspace_id == workspace_id]
        if action is not None:
            filters.append(AuditLog.action == action)
        if entity_type is not None:
            filters.append(AuditLog.entity_type == entity_type)
        total = int(
            self._session.scalar(select(func.count()).select_from(AuditLog).where(*filters)) or 0
        )
        rows = list(
            self._session.scalars(
                select(AuditLog)
                .where(*filters)
                .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total
