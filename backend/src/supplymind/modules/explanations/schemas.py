"""Explanation request/response contracts (master-prompt §12.2 / §12.4)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

AllowedAction = Literal[
    "order_earlier",
    "check_backup_vendor",
    "review_stock_count",
    "monitor",
]

FactorId = Literal[
    "stock_position",
    "vendor_reliability",
    "seasonality",
    "fx_rate",
]


class RiskFacts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    band: str | None = None
    stockout_chance_pct: int | None = None
    days_of_cover: float | None = None
    expected_arrival_days: float | None = None
    confidence: str | None = None


class InventoryFacts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stock_on_hand: float
    daily_demand: float | None = None
    reorder_threshold: float
    # Omitted until a verified formula exists (D-028). Do not invent.
    suggested_reorder_qty: float | None = None


class FactorFact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: FactorId
    share_pct: int | None = None
    evidence_tier: str
    fresh: bool | None = None


class ExplanationRequest(BaseModel):
    """Payload sent to the provider — built only from persisted backend facts."""

    model_config = ConfigDict(extra="forbid")

    schema_version: int = 1
    prompt_version: str
    product_label: str
    risk: RiskFacts
    inventory: InventoryFacts
    factors: list[FactorFact]
    data_warnings: list[str] = Field(default_factory=list)
    allowed_actions: list[AllowedAction]


class RecommendedAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: AllowedAction
    text: str = Field(max_length=300)


class FactorExplanation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: FactorId
    explanation: str = Field(max_length=240)


class ExplanationContent(BaseModel):
    """Strict provider response (§12.4)."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(max_length=200)
    factors: list[FactorExplanation]
    explanation: str = Field(max_length=700)
    recommended_action: RecommendedAction
    warnings: list[str] = Field(default_factory=list)


class ProviderResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: ExplanationContent
    source: Literal["ai", "fallback"]
    provider: str | None = None
    model: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    estimated_cost: Decimal | None = None
    fallback_reason: str | None = None


class ExplanationView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    snapshot_id: UUID
    product_id: UUID
    input_hash: str
    schema_version: int
    content: ExplanationContent
    source: str
    provider: str | None = None
    model: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    estimated_cost: Decimal | None = None
    created_at: datetime
    status: Literal["ready", "generating", "unavailable"] = "ready"
    message: str | None = None


class ExplanationGenerateResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    explanation: ExplanationView | None = None
    status: Literal["ready", "generating", "unavailable"]
    message: str | None = None
    job_id: UUID | None = None
