"""AI usage read API schemas."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class AiUsageView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    period_start: date
    period_end: date
    requests: int = Field(ge=0)
    prompt_tokens: int = Field(ge=0)
    completion_tokens: int = Field(ge=0)
    estimated_cost: Decimal
    blocked_requests: int = Field(ge=0)
    token_cap: int | None = None
    cost_cap: Decimal | None = None
    live_ai_allowed: bool
