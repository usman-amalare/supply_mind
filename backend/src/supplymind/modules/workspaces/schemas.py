"""Workspace company profile, notification prefs, and risk-factor selection."""

from __future__ import annotations

from decimal import Decimal
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from supplymind.db.enums import RiskFactor


class WorkspacePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    industry: str | None = Field(default=None, max_length=120)
    size_band: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("At least one field is required")
        return self


class NotificationPrefs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipient_emails: list[str] = Field(max_length=20)
    cooldown_hours: int = Field(ge=1, le=168)


class WorkspaceSettingsView(BaseModel):
    notification_prefs: NotificationPrefs
    enabled_risk_factors: list[RiskFactor]
    fx_delay_beta: Decimal | None = None
    fx_rate_type: str | None = None


class WorkspaceSettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notification_prefs: NotificationPrefs | None = None
    enabled_risk_factors: list[RiskFactor] | None = None
    fx_delay_beta: Decimal | None = Field(default=None, ge=0)
    fx_rate_type: str | None = Field(default=None, min_length=1, max_length=64)

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("At least one field is required")
        return self
