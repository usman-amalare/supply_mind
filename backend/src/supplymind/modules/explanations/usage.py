"""Per-workspace AI usage metering. Caps from settings; D-008 remains unresolved."""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.tenancy import TenantContext
from supplymind.modules.audit.repository import AuditRepository
from supplymind.modules.explanations.repository import AiUsageRepository
from supplymind.modules.explanations.usage_schemas import AiUsageView
from supplymind.modules.workspaces.models import WorkspaceSettings


class UsageGate:
    def __init__(
        self,
        session: Session,
        tenant: TenantContext,
        *,
        clock: Clock,
        settings: Settings,
        actor_id: UUID | None = None,
        request_id: str | None = None,
        audit: AuditRepository | None = None,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._usage = AiUsageRepository(session, tenant)
        self._clock = clock
        self._settings = settings
        self._actor_id = actor_id
        self._request_id = request_id
        self._audit = audit if audit is not None else AuditRepository(session)

    def period_start(self) -> date:
        now = self._clock.now().date()
        return date(now.year, now.month, 1)

    def period_end(self) -> date:
        start = self.period_start()
        last_day = calendar.monthrange(start.year, start.month)[1]
        return date(start.year, start.month, last_day)

    def effective_caps(self) -> tuple[int | None, Decimal | None]:
        """Workspace caps override env when set; null keeps live AI gated off."""
        settings_row = self._session.scalar(
            select(WorkspaceSettings).where(
                WorkspaceSettings.workspace_id == self._tenant.workspace_id
            )
        )
        token_cap = self._settings.ai_monthly_token_cap
        cost_cap = self._settings.ai_monthly_cost_cap
        if settings_row is not None:
            if settings_row.ai_monthly_token_cap is not None:
                token_cap = settings_row.ai_monthly_token_cap
            if settings_row.ai_monthly_cost_cap is not None:
                cost_cap = settings_row.ai_monthly_cost_cap
        return token_cap, cost_cap

    def live_ai_allowed(self) -> bool:
        if not self._settings.explanations_configured():
            return False
        token_cap, cost_cap = self.effective_caps()
        return token_cap is not None and cost_cap is not None

    def would_exceed(
        self,
        *,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        estimated_cost: Decimal | None = None,
    ) -> bool:
        token_cap, cost_cap = self.effective_caps()
        if token_cap is None or cost_cap is None:
            return True
        row = self._usage.ensure_period(self.period_start())
        next_tokens = row.prompt_tokens + row.completion_tokens + prompt_tokens + completion_tokens
        if next_tokens > token_cap:
            return True
        add_cost = estimated_cost if estimated_cost is not None else Decimal("0")
        if row.estimated_cost + add_cost > cost_cap:
            return True
        return False

    def record_blocked(self) -> None:
        period = self.period_start()
        row = self._usage.ensure_period(period)
        row.blocked_requests += 1
        token_cap, cost_cap = self.effective_caps()
        self._audit.append(
            workspace_id=self._tenant.workspace_id,
            actor=str(self._actor_id) if self._actor_id else "system:explanations",
            action="ai_cap_blocked",
            entity_type="ai_usage",
            entity_id=row.id,
            before=None,
            after={
                "period": period.isoformat(),
                "blocked_requests": row.blocked_requests,
                "token_cap": token_cap,
                "cost_cap": None if cost_cap is None else format(cost_cap, "f"),
            },
            request_id=self._request_id,
        )

    def record_success(
        self,
        *,
        prompt_tokens: int | None,
        completion_tokens: int | None,
        estimated_cost: Decimal | None,
    ) -> None:
        row = self._usage.ensure_period(self.period_start())
        row.requests += 1
        if prompt_tokens is not None:
            row.prompt_tokens += prompt_tokens
        if completion_tokens is not None:
            row.completion_tokens += completion_tokens
        if estimated_cost is not None:
            row.estimated_cost += estimated_cost

    def current_usage(self) -> AiUsageView:
        period = self.period_start()
        token_cap, cost_cap = self.effective_caps()
        row = self._usage.get(period)
        return AiUsageView(
            period_start=period,
            period_end=self.period_end(),
            requests=0 if row is None else row.requests,
            prompt_tokens=0 if row is None else row.prompt_tokens,
            completion_tokens=0 if row is None else row.completion_tokens,
            estimated_cost=Decimal("0") if row is None else row.estimated_cost,
            blocked_requests=0 if row is None else row.blocked_requests,
            token_cap=token_cap,
            cost_cap=cost_cap,
            live_ai_allowed=self.live_ai_allowed(),
        )
