"""Cross-tenant reads for platform administration. Not for workspace AuthContext."""

from __future__ import annotations

from datetime import date
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from supplymind.db.enums import AlertStatus, MembershipRole
from supplymind.modules.alerts.models import Alert
from supplymind.modules.audit.models import AuditLog
from supplymind.modules.catalog.models import Product
from supplymind.modules.explanations.models import AiUsage
from supplymind.modules.identity.models import Session as SessionRecord
from supplymind.modules.identity.models import User
from supplymind.modules.workspaces.models import Membership, Workspace


class PlatformAdminRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def count_workspaces(self, *, suspended: bool | None = None) -> int:
        q = select(func.count()).select_from(Workspace)
        if suspended is True:
            q = q.where(Workspace.suspended_at.is_not(None))
        elif suspended is False:
            q = q.where(Workspace.suspended_at.is_(None))
        return int(self._session.scalar(q) or 0)

    def count_users(self, *, active: bool | None = None) -> int:
        q = select(func.count()).select_from(User)
        if active is True:
            q = q.where(User.is_active.is_(True))
        elif active is False:
            q = q.where(User.is_active.is_(False))
        return int(self._session.scalar(q) or 0)

    def count_products(self) -> int:
        return int(self._session.scalar(select(func.count()).select_from(Product)) or 0)

    def count_open_alerts(self) -> int:
        return int(
            self._session.scalar(
                select(func.count())
                .select_from(Alert)
                .where(Alert.status == AlertStatus.OPEN)
            )
            or 0
        )

    def ai_usage_totals_for_period(
        self, period: date
    ) -> tuple[int, int, int, object | None, int]:
        return self._session.execute(
            select(
                func.coalesce(func.sum(AiUsage.requests), 0),
                func.coalesce(func.sum(AiUsage.prompt_tokens), 0),
                func.coalesce(func.sum(AiUsage.completion_tokens), 0),
                func.sum(AiUsage.estimated_cost),
                func.coalesce(func.sum(AiUsage.blocked_requests), 0),
            ).where(AiUsage.period == period)
        ).one()

    def get_workspace(self, workspace_id: UUID) -> Workspace | None:
        return self._session.get(Workspace, workspace_id)

    def member_count(self, workspace_id: UUID) -> int:
        return int(
            self._session.scalar(
                select(func.count())
                .select_from(Membership)
                .where(Membership.workspace_id == workspace_id)
            )
            or 0
        )

    def owner_email(self, workspace_id: UUID) -> str | None:
        return self._session.scalar(
            select(User.email)
            .join(Membership, Membership.user_id == User.id)
            .where(
                Membership.workspace_id == workspace_id,
                Membership.role == MembershipRole.OWNER,
            )
            .limit(1)
        )

    def get_user(self, user_id: UUID) -> User | None:
        return self._session.get(User, user_id)

    def membership_count(self, user_id: UUID) -> int:
        return int(
            self._session.scalar(
                select(func.count()).select_from(Membership).where(Membership.user_id == user_id)
            )
            or 0
        )

    def memberships_with_workspaces(self, user_id: UUID) -> list[tuple[Membership, Workspace]]:
        rows = self._session.execute(
            select(Membership, Workspace)
            .join(Workspace, Workspace.id == Membership.workspace_id)
            .where(Membership.user_id == user_id)
            .order_by(Workspace.name)
        ).all()
        return [(m, w) for m, w in rows]

    def active_session_count(self, user_id: UUID) -> int:
        return int(
            self._session.scalar(
                select(func.count())
                .select_from(SessionRecord)
                .where(SessionRecord.user_id == user_id, SessionRecord.revoked_at.is_(None))
            )
            or 0
        )

    def list_ai_usage(
        self,
        *,
        page: int,
        page_size: int,
        period: date | None,
        workspace_id: UUID | None,
    ) -> tuple[list[tuple[AiUsage, str]], int]:
        stmt = select(AiUsage, Workspace.name).join(
            Workspace, Workspace.id == AiUsage.workspace_id
        )
        count_stmt = select(func.count()).select_from(AiUsage)
        if period is not None:
            stmt = stmt.where(AiUsage.period == period)
            count_stmt = count_stmt.where(AiUsage.period == period)
        if workspace_id is not None:
            stmt = stmt.where(AiUsage.workspace_id == workspace_id)
            count_stmt = count_stmt.where(AiUsage.workspace_id == workspace_id)
        total = int(self._session.scalar(count_stmt) or 0)
        rows = self._session.execute(
            stmt.order_by(AiUsage.period.desc(), AiUsage.workspace_id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return [(u, name) for u, name in rows], total

    def workspace_ai_usage(self, workspace_id: UUID, period: date) -> AiUsage | None:
        return self._session.scalar(
            select(AiUsage).where(AiUsage.workspace_id == workspace_id, AiUsage.period == period)
        )

    def list_audit(
        self,
        *,
        page: int,
        page_size: int,
        action: str | None,
        entity_type: str | None,
    ) -> tuple[list[AuditLog], int]:
        stmt = select(AuditLog)
        count_stmt = select(func.count()).select_from(AuditLog)
        if action:
            stmt = stmt.where(AuditLog.action == action)
            count_stmt = count_stmt.where(AuditLog.action == action)
        if entity_type:
            stmt = stmt.where(AuditLog.entity_type == entity_type)
            count_stmt = count_stmt.where(AuditLog.entity_type == entity_type)
        total = int(self._session.scalar(count_stmt) or 0)
        rows = list(
            self._session.scalars(
                stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total

    def list_workspaces(
        self,
        *,
        page: int,
        page_size: int,
        q: str | None,
        status: str | None,
    ) -> tuple[list[Workspace], int]:
        stmt = select(Workspace)
        count_stmt = select(func.count()).select_from(Workspace)
        if q:
            pattern = f"%{q.strip()}%"
            stmt = stmt.where(Workspace.name.ilike(pattern))
            count_stmt = count_stmt.where(Workspace.name.ilike(pattern))
        if status == "active":
            stmt = stmt.where(Workspace.suspended_at.is_(None))
            count_stmt = count_stmt.where(Workspace.suspended_at.is_(None))
        elif status == "suspended":
            stmt = stmt.where(Workspace.suspended_at.is_not(None))
            count_stmt = count_stmt.where(Workspace.suspended_at.is_not(None))
        total = int(self._session.scalar(count_stmt) or 0)
        rows = list(
            self._session.scalars(
                stmt.order_by(Workspace.created_at.desc(), Workspace.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total

    def list_users(
        self,
        *,
        page: int,
        page_size: int,
        q: str | None,
        active: bool | None,
    ) -> tuple[list[User], int]:
        stmt = select(User)
        count_stmt = select(func.count()).select_from(User)
        if q:
            pattern = f"%{q.strip()}%"
            stmt = stmt.where(User.email.ilike(pattern))
            count_stmt = count_stmt.where(User.email.ilike(pattern))
        if active is True:
            stmt = stmt.where(User.is_active.is_(True))
            count_stmt = count_stmt.where(User.is_active.is_(True))
        elif active is False:
            stmt = stmt.where(User.is_active.is_(False))
            count_stmt = count_stmt.where(User.is_active.is_(False))
        total = int(self._session.scalar(count_stmt) or 0)
        rows = list(
            self._session.scalars(
                stmt.order_by(User.created_at.desc(), User.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total
