"""Platform administration orchestration. Cross-tenant; audited mutations."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy.orm import Session

from supplymind.api.deps import PlatformAdminContext
from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.errors import AppError
from supplymind.modules.audit.repository import AuditRepository
from supplymind.modules.identity.repository import AccountRepository
from supplymind.modules.jobs.heartbeat import count_recent_workers, latest_worker_heartbeat
from supplymind.modules.jobs.service import JobService
from supplymind.modules.platform_admin.repository import PlatformAdminRepository
from supplymind.modules.platform_admin.schemas import (
    PlatformAdminMe,
    PlatformAiUsagePage,
    PlatformAiUsageRow,
    PlatformAuditItem,
    PlatformAuditPage,
    PlatformHealth,
    PlatformJobSummary,
    PlatformMembershipView,
    PlatformOverview,
    PlatformSettingsView,
    PlatformUserDetail,
    PlatformUserListItem,
    PlatformUserPage,
    PlatformWorkspaceDetail,
    PlatformWorkspaceListItem,
    PlatformWorkspacePage,
)

PLATFORM_PERMISSIONS = [
    "platform.dashboard.read",
    "platform.workspaces.read",
    "platform.workspaces.manage",
    "platform.users.read",
    "platform.users.manage",
    "platform.usage.read",
    "platform.jobs.read",
    "platform.health.read",
    "platform.audit.read",
    "platform.settings.read",
]

_WORKER_STALE = timedelta(minutes=5)


class PlatformAdminService:
    def __init__(
        self,
        session: Session,
        settings: Settings,
        clock: Clock,
        *,
        request_id: str | None = None,
    ) -> None:
        self._session = session
        self._settings = settings
        self._clock = clock
        self._request_id = request_id
        self._repo = PlatformAdminRepository(session)
        self._audit = AuditRepository(session)
        self._accounts = AccountRepository(session)

    def me(self, admin: PlatformAdminContext) -> PlatformAdminMe:
        return PlatformAdminMe(
            user_id=admin.user_id,
            email=admin.email,
            permissions=list(PLATFORM_PERMISSIONS),
        )

    def overview(self) -> PlatformOverview:
        now = self._clock.now()
        period = date(now.year, now.month, 1)
        reqs, prompt, completion, cost, blocked = self._repo.ai_usage_totals_for_period(period)
        jobs = JobService(self._session, clock=self._clock, settings=self._settings).summary()
        counts = jobs["counts"]
        assert isinstance(counts, dict)
        hb_status, hb_at = self._worker_status(now)
        return PlatformOverview(
            workspaces_total=self._repo.count_workspaces(),
            workspaces_active=self._repo.count_workspaces(suspended=False),
            workspaces_suspended=self._repo.count_workspaces(suspended=True),
            users_total=self._repo.count_users(),
            users_active=self._repo.count_users(active=True),
            users_inactive=self._repo.count_users(active=False),
            products_total=self._repo.count_products(),
            open_alerts_total=self._repo.count_open_alerts(),
            ai_period_start=period,
            ai_requests=int(reqs),
            ai_prompt_tokens=int(prompt),
            ai_completion_tokens=int(completion),
            ai_estimated_cost=cost if isinstance(cost, Decimal) else None,
            ai_blocked_requests=int(blocked),
            jobs_pending=_as_int(counts.get("pending", 0)),
            jobs_failed=_as_int(counts.get("failed", 0)),
            worker_heartbeat_status=hb_status,
            worker_last_seen_at=hb_at,
            generated_at=now,
        )

    def list_workspaces(
        self, *, page: int, page_size: int, q: str | None, status: str | None
    ) -> PlatformWorkspacePage:
        rows, total = self._repo.list_workspaces(
            page=page, page_size=page_size, q=q, status=status
        )
        items = [self._workspace_item(w) for w in rows]
        return PlatformWorkspacePage(items=items, total=total, page=page, page_size=page_size)

    def get_workspace(self, workspace_id: UUID) -> PlatformWorkspaceDetail:
        workspace = self._repo.get_workspace(workspace_id)
        if workspace is None:
            raise AppError("not_found", "Workspace not found.", status_code=404)
        base = self._workspace_item(workspace)
        now = self._clock.now()
        period = date(now.year, now.month, 1)
        usage = self._repo.workspace_ai_usage(workspace_id, period)
        return PlatformWorkspaceDetail(
            **base.model_dump(),
            suspended_by_user_id=workspace.suspended_by_user_id,
            ai_requests=None if usage is None else usage.requests,
            ai_estimated_cost=None if usage is None else usage.estimated_cost,
            ai_period_start=None if usage is None else usage.period,
        )

    def suspend_workspace(
        self, admin: PlatformAdminContext, workspace_id: UUID, reason: str
    ) -> PlatformWorkspaceDetail:
        workspace = self._repo.get_workspace(workspace_id)
        if workspace is None:
            raise AppError("not_found", "Workspace not found.", status_code=404)
        if workspace.suspended_at is not None:
            raise AppError("conflict", "Workspace is already suspended.", status_code=409)
        now = self._clock.now()
        before: dict[str, object] = {"suspended_at": None}
        workspace.suspended_at = now
        workspace.suspended_reason = reason.strip()
        workspace.suspended_by_user_id = admin.user_id
        self._audit.append(
            workspace_id=workspace.id,
            actor=str(admin.user_id),
            action="platform.workspace_suspended",
            entity_type="workspace",
            entity_id=workspace.id,
            before=before,
            after={
                "suspended_at": now.isoformat(),
                "reason": reason.strip(),
                "by": str(admin.user_id),
            },
            request_id=self._request_id,
        )
        return self.get_workspace(workspace_id)

    def reactivate_workspace(
        self, admin: PlatformAdminContext, workspace_id: UUID, reason: str
    ) -> PlatformWorkspaceDetail:
        workspace = self._repo.get_workspace(workspace_id)
        if workspace is None:
            raise AppError("not_found", "Workspace not found.", status_code=404)
        if workspace.suspended_at is None:
            raise AppError("conflict", "Workspace is not suspended.", status_code=409)
        before: dict[str, object] = {
            "suspended_at": workspace.suspended_at.isoformat(),
            "reason": workspace.suspended_reason,
        }
        workspace.suspended_at = None
        workspace.suspended_reason = None
        workspace.suspended_by_user_id = None
        self._audit.append(
            workspace_id=workspace.id,
            actor=str(admin.user_id),
            action="platform.workspace_reactivated",
            entity_type="workspace",
            entity_id=workspace.id,
            before=before,
            after={"reason": reason.strip(), "by": str(admin.user_id)},
            request_id=self._request_id,
        )
        return self.get_workspace(workspace_id)

    def list_users(
        self, *, page: int, page_size: int, q: str | None, active: bool | None
    ) -> PlatformUserPage:
        rows, total = self._repo.list_users(page=page, page_size=page_size, q=q, active=active)
        items = [
            PlatformUserListItem(
                id=u.id,
                email=u.email,
                is_active=u.is_active,
                is_platform_admin=u.is_platform_admin,
                email_verified_at=u.email_verified_at,
                created_at=u.created_at,
                membership_count=self._repo.membership_count(u.id),
            )
            for u in rows
        ]
        return PlatformUserPage(items=items, total=total, page=page, page_size=page_size)

    def get_user(self, user_id: UUID) -> PlatformUserDetail:
        user = self._repo.get_user(user_id)
        if user is None:
            raise AppError("not_found", "User not found.", status_code=404)
        memberships = [
            PlatformMembershipView(
                workspace_id=w.id,
                workspace_name=w.name,
                role=m.role.value,
                workspace_suspended=w.suspended_at is not None,
            )
            for m, w in self._repo.memberships_with_workspaces(user_id)
        ]
        return PlatformUserDetail(
            id=user.id,
            email=user.email,
            is_active=user.is_active,
            is_platform_admin=user.is_platform_admin,
            email_verified_at=user.email_verified_at,
            created_at=user.created_at,
            membership_count=len(memberships),
            memberships=memberships,
            active_session_count=self._repo.active_session_count(user_id),
        )

    def suspend_user(
        self, admin: PlatformAdminContext, user_id: UUID, reason: str
    ) -> PlatformUserDetail:
        if user_id == admin.user_id:
            raise AppError("conflict", "Cannot suspend your own account.", status_code=409)
        user = self._repo.get_user(user_id)
        if user is None:
            raise AppError("not_found", "User not found.", status_code=404)
        if not user.is_active:
            raise AppError("conflict", "User is already suspended.", status_code=409)
        user.is_active = False
        revoked = self._accounts.revoke_all_for_user(user_id, self._clock.now())
        self._audit.append(
            workspace_id=None,
            actor=str(admin.user_id),
            action="platform.user_suspended",
            entity_type="user",
            entity_id=user_id,
            before={"is_active": True},
            after={
                "is_active": False,
                "reason": reason.strip(),
                "sessions_revoked": revoked,
            },
            request_id=self._request_id,
        )
        return self.get_user(user_id)

    def reactivate_user(
        self, admin: PlatformAdminContext, user_id: UUID, reason: str
    ) -> PlatformUserDetail:
        user = self._repo.get_user(user_id)
        if user is None:
            raise AppError("not_found", "User not found.", status_code=404)
        if user.is_active:
            raise AppError("conflict", "User is already active.", status_code=409)
        user.is_active = True
        self._audit.append(
            workspace_id=None,
            actor=str(admin.user_id),
            action="platform.user_reactivated",
            entity_type="user",
            entity_id=user_id,
            before={"is_active": False},
            after={"is_active": True, "reason": reason.strip()},
            request_id=self._request_id,
        )
        return self.get_user(user_id)

    def revoke_sessions(
        self, admin: PlatformAdminContext, user_id: UUID, reason: str
    ) -> PlatformUserDetail:
        user = self._repo.get_user(user_id)
        if user is None:
            raise AppError("not_found", "User not found.", status_code=404)
        revoked = self._accounts.revoke_all_for_user(user_id, self._clock.now())
        self._audit.append(
            workspace_id=None,
            actor=str(admin.user_id),
            action="platform.user_sessions_revoked",
            entity_type="user",
            entity_id=user_id,
            before=None,
            after={"sessions_revoked": revoked, "reason": reason.strip()},
            request_id=self._request_id,
        )
        return self.get_user(user_id)

    def list_ai_usage(
        self,
        *,
        page: int,
        page_size: int,
        period: date | None,
        workspace_id: UUID | None,
    ) -> PlatformAiUsagePage:
        now = self._clock.now()
        effective = period or date(now.year, now.month, 1)
        rows, total = self._repo.list_ai_usage(
            page=page, page_size=page_size, period=effective, workspace_id=workspace_id
        )
        items = [
            PlatformAiUsageRow(
                workspace_id=u.workspace_id,
                workspace_name=name,
                period=u.period,
                requests=u.requests,
                prompt_tokens=u.prompt_tokens,
                completion_tokens=u.completion_tokens,
                estimated_cost=u.estimated_cost,
                blocked_requests=u.blocked_requests,
            )
            for u, name in rows
        ]
        return PlatformAiUsagePage(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            period_filter=effective,
        )

    def job_summary(self) -> PlatformJobSummary:
        now = self._clock.now()
        raw = JobService(self._session, clock=self._clock, settings=self._settings).summary()
        counts = raw["counts"]
        assert isinstance(counts, dict)
        hb_status, hb_at = self._worker_status(now)
        return PlatformJobSummary(
            pending=int(counts["pending"]),
            running=int(counts["running"]),
            succeeded=int(counts["succeeded"]),
            failed=int(counts["failed"]),
            cancelled=int(counts["cancelled"]),
            retry_exhausted=_as_int(raw.get("retry_exhausted", 0)),
            abandoned_running=_as_int(raw.get("abandoned_running", 0)),
            generated_at=now,
            worker_heartbeat_status=hb_status,
            worker_last_seen_at=hb_at,
            recent_workers=count_recent_workers(self._session, since=now - _WORKER_STALE),
        )

    def health(self) -> PlatformHealth:
        now = self._clock.now()
        db_ok = True
        try:
            self._repo.count_users()
        except Exception:
            db_ok = False
        hb_status, hb_at = self._worker_status(now)
        smtp_host = bool(self._settings.smtp_host)
        smtp_from = bool(self._settings.smtp_from)
        return PlatformHealth(
            database="ok" if db_ok else "error",
            worker_heartbeat_status=hb_status,
            worker_last_seen_at=hb_at,
            smtp_configured=bool(self._settings.smtp_enabled and smtp_host and smtp_from),
            smtp_enabled=bool(self._settings.smtp_enabled),
            ai_provider=self._settings.ai_provider,
            ai_live_configured=self._settings.explanations_configured(),
            fx_provider=self._settings.fx_provider,
            generated_at=now,
        )

    def list_audit(
        self, *, page: int, page_size: int, action: str | None, entity_type: str | None
    ) -> PlatformAuditPage:
        rows, total = self._repo.list_audit(
            page=page, page_size=page_size, action=action, entity_type=entity_type
        )
        items = [
            PlatformAuditItem(
                id=r.id,
                workspace_id=r.workspace_id,
                actor=r.actor,
                action=r.action,
                entity_type=r.entity_type,
                entity_id=r.entity_id,
                after=r.after,
                created_at=r.created_at,
                request_id=r.request_id,
            )
            for r in rows
        ]
        return PlatformAuditPage(items=items, total=total, page=page, page_size=page_size)

    def settings(self) -> PlatformSettingsView:
        return PlatformSettingsView(
            app_env=self._settings.app_env,
            ai_provider=self._settings.ai_provider,
            openai_configured=self._settings.openai_explanations_configured(),
            gemini_configured=self._settings.gemini_explanations_configured(),
            ai_live_configured=self._settings.explanations_configured(),
            openai_model_set=bool(self._settings.openai_model),
            gemini_model_set=bool(self._settings.gemini_model),
            smtp_enabled=bool(self._settings.smtp_enabled),
            smtp_configured=bool(
                self._settings.smtp_enabled
                and self._settings.smtp_host
                and self._settings.smtp_from
            ),
            fx_provider=self._settings.fx_provider,
            ops_token_configured=bool(
                self._settings.ops_token and self._settings.ops_token.get_secret_value().strip()
            ),
        )

    def _workspace_item(self, workspace: object) -> PlatformWorkspaceListItem:
        from supplymind.modules.workspaces.models import Workspace

        assert isinstance(workspace, Workspace)
        return PlatformWorkspaceListItem(
            id=workspace.id,
            name=workspace.name,
            industry=workspace.industry,
            size_band=workspace.size_band,
            currency=workspace.currency,
            timezone=workspace.timezone,
            onboarding_step=workspace.onboarding_step.value,
            onboarding_completed_at=workspace.onboarding_completed_at,
            created_at=workspace.created_at,
            suspended_at=workspace.suspended_at,
            suspended_reason=workspace.suspended_reason,
            member_count=self._repo.member_count(workspace.id),
            owner_email=self._repo.owner_email(workspace.id),
        )

    def _worker_status(
        self, now: datetime
    ) -> tuple[Literal["ok", "stale", "unavailable"], datetime | None]:
        latest = latest_worker_heartbeat(self._session)
        if latest is None:
            return "unavailable", None
        seen = latest.last_seen_at
        if seen.tzinfo is None:
            seen = seen.replace(tzinfo=UTC)
        if now - seen > _WORKER_STALE:
            return "stale", seen
        return "ok", seen


def _as_int(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return 0
