"""Onboarding status and advance responses."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from supplymind.db.enums import OnboardingStep, RiskFactor


class OnboardingChecklist(BaseModel):
    company_profile_complete: bool
    active_vendor_count: int
    active_product_with_primary_count: int
    enabled_risk_factors: list[RiskFactor]


class OnboardingStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step: OnboardingStep
    completed_at: datetime | None
    next_step: OnboardingStep | None
    can_advance: bool
    blocking_reasons: list[str]
    checklist: OnboardingChecklist
