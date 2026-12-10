"""Risk API schemas."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class RiskSnapshotView(BaseModel):
    id: UUID
    product_id: UUID
    computed_at: datetime
    engine_version: str
    result_status: str
    stockout_probability: Decimal | None
    risk_band: str | None
    days_of_cover: Decimal | None
    expected_arrival_days: Decimal | None = None
    expected_shortfall_days: Decimal | None = None
    confidence: str | None
    confidence_score: int | None = None
    demand_mean: Decimal | None = None
    demand_std: Decimal | None = None
    demand_pattern: str | None = None
    available_stock: Decimal | None = None
    reorder_point_reached: bool = False
    flags: list[str] = Field(default_factory=list)
    evidence: dict[str, object]
    contributions: dict[str, object]
    data_quality: dict[str, object]
    inputs_hash: str


class RiskRecalculateResponse(BaseModel):
    snapshot: RiskSnapshotView
    reused_existing: bool
