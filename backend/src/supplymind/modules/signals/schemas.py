"""FX API schemas."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class FxManualCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rate: Decimal = Field(gt=0)
    observed_on: date
    rate_type: str = Field(min_length=1, max_length=64)
    note: str | None = Field(default=None, max_length=500)


class FxStatusView(BaseModel):
    pair: str
    available: bool
    stale: bool
    provider: str
    rate_type: str | None = None
    rate: str | None = None
    observed_on: str | None = None
    source: str | None = None
    fetched_at: str | None = None
    message: str | None = None


class FxRefreshView(BaseModel):
    refreshed: bool
    provider: str
    kept_last_good: bool | None = None
    created: bool | None = None
    message: str | None = None
    latest: FxStatusView
