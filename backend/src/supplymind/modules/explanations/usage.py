"""Per-workspace AI usage metering. Caps from settings; D-008 remains unresolved."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.tenancy import TenantContext
from supplymind.modules.explanations.repository import AiUsageRepository
from supplymind.modules.workspaces.models import WorkspaceSettings


class UsageGate:
    def __init__(
        self,
        session: Session,
        tenant: TenantContext,
        *,
        clock: Clock,
        settings: Settings,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._usage = AiUsageRepository(session, tenant)
        self._clock = clock
        self._settings = settings

    def period_start(self) -> date:
        now = self._clock.now().date()
        return date(now.year, now.month, 1)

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
        row = self._usage.ensure_period(self.period_start())
        row.blocked_requests += 1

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
