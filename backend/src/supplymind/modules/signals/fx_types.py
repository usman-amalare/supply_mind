"""FX observation contract (master prompt Section 13.1)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True, slots=True)
class FxObservation:
    pair: str
    rate: Decimal
    rate_type: str
    observed_on: date
    source: str
    fetched_at: datetime
    raw_ref: str | None = None


class FxRateProvider(Protocol):
    def get_rate(self, pair: str, on_date: date | None = None) -> FxObservation: ...

    @property
    def source_id(self) -> str: ...

    @property
    def rate_type(self) -> str: ...
