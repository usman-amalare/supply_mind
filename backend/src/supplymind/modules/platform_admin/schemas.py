"""Platform-admin API schemas. No secrets, hashes, or ops tokens."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PlatformAdminMe(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: UUID
    email: str
    permissions: list[str]


class PlatformOverview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workspaces_total: int
    workspaces_active: int
    workspaces_suspended: int
    users_total: int
    users_active: int
    users_inactive: int
    products_total: int | None = None
    open_alerts_total: int | None = None
    ai_period_start: date | None = None
    ai_requests: int | None = None
    ai_prompt_tokens: int | None = None
    ai_completion_tokens: int | None = None
    ai_estimated_cost: Decimal | None = None
    ai_blocked_requests: int | None = None
    jobs_pending: int | None = None
    jobs_failed: int | None = None
    worker_heartbeat_status: Literal["ok", "stale", "unavailable"]
    worker_last_seen_at: datetime | None = None
    generated_at: datetime


class ReasonBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=3, max_length=500)


class PlatformWorkspaceListItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    name: str
    industry: str | None
    size_band: str | None
    currency: str
    timezone: str
    onboarding_step: str
    onboarding_completed_at: datetime | None
    created_at: datetime
    suspended_at: datetime | None
    suspended_reason: str | None
    member_count: int
    owner_email: str | None


class PlatformWorkspaceDetail(PlatformWorkspaceListItem):
    suspended_by_user_id: UUID | None
    ai_requests: int | None = None
    ai_estimated_cost: Decimal | None = None
    ai_period_start: date | None = None


class PlatformWorkspacePage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PlatformWorkspaceListItem]
    total: int
    page: int
    page_size: int


class PlatformMembershipView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workspace_id: UUID
    workspace_name: str
    role: str
    workspace_suspended: bool


class PlatformUserListItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    email: str
    is_active: bool
    is_platform_admin: bool
    email_verified_at: datetime | None
    created_at: datetime
    membership_count: int


class PlatformUserDetail(PlatformUserListItem):
    memberships: list[PlatformMembershipView]
    active_session_count: int


class PlatformUserPage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PlatformUserListItem]
    total: int
    page: int
    page_size: int


class PlatformAiUsageRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workspace_id: UUID
    workspace_name: str
    period: date
    requests: int
    prompt_tokens: int
    completion_tokens: int
    estimated_cost: Decimal | None
    blocked_requests: int


class PlatformAiUsagePage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PlatformAiUsageRow]
    total: int
    page: int
    page_size: int
    period_filter: date | None = None


class PlatformJobSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pending: int
    running: int
    succeeded: int
    failed: int
    cancelled: int
    retry_exhausted: int
    abandoned_running: int
    generated_at: datetime
    worker_heartbeat_status: Literal["ok", "stale", "unavailable"]
    worker_last_seen_at: datetime | None
    recent_workers: int


class PlatformHealth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    api: Literal["ok"] = "ok"
    database: Literal["ok", "error"]
    worker_heartbeat_status: Literal["ok", "stale", "unavailable"]
    worker_last_seen_at: datetime | None
    smtp_configured: bool
    smtp_enabled: bool
    ai_provider: str
    ai_live_configured: bool
    fx_provider: str
    generated_at: datetime


class PlatformAuditItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    workspace_id: UUID | None
    actor: str | None
    action: str
    entity_type: str
    entity_id: UUID | None
    after: dict[str, object] | None
    created_at: datetime
    request_id: str | None


class PlatformAuditPage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[PlatformAuditItem]
    total: int
    page: int
    page_size: int


class PlatformSettingsView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    app_env: str
    ai_provider: str
    openai_configured: bool
    gemini_configured: bool
    ai_live_configured: bool
    openai_model_set: bool
    gemini_model_set: bool
    smtp_enabled: bool
    smtp_configured: bool
    fx_provider: str
    ops_token_configured: bool
    # Never include secret values.
