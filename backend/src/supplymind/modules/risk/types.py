"""Pure dataclasses for risk inputs and outputs (no ORM)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DailySalePoint:
    day: date
    quantity: Decimal


@dataclass(frozen=True, slots=True)
class CoverageWindow:
    covered_from: date
    covered_to: date


@dataclass(frozen=True, slots=True)
class DeliveredOrderObservation:
    order_date: date
    expected_date: date
    actual_delivery_date: date


@dataclass(frozen=True, slots=True)
class OpenOrderObservation:
    expected_date: date
    qty_outstanding: Decimal


@dataclass(frozen=True, slots=True)
class RiskInputs:
    product_id: UUID
    workspace_id: UUID
    as_of: date
    stock: Decimal
    reorder_threshold: Decimal
    sales: tuple[DailySalePoint, ...]
    coverage: CoverageWindow | None
    primary_vendor_id: UUID | None
    typical_lead_time_days: int | None
    delivered_orders: tuple[DeliveredOrderObservation, ...]
    open_orders: tuple[OpenOrderObservation, ...]
    last_stock_adjustment_at: datetime | None
    alert_thresholds: dict[str, float]
    seasonality_multiplier: float = 1.0


@dataclass(slots=True)
class DiscretePmf:
    """Integer-day probability mass. Weights must sum to 1."""

    weights: dict[int, float]

    def expectation(self) -> float:
        return sum(day * weight for day, weight in self.weights.items())


@dataclass(slots=True)
class DemandEstimate:
    mean: float
    std: float
    covered_days: int
    zero_fraction: float
    intermittent: bool
    status: str  # ok | insufficient
    series: list[float] = field(default_factory=list)


@dataclass(slots=True)
class AssessmentResult:
    engine_version: str
    computed_at: datetime
    product_id: UUID
    workspace_id: UUID
    result_status: str  # ok | insufficient_evidence
    stock: Decimal
    demand_mean: float | None
    demand_std: float | None
    demand_pattern: str | None
    days_of_cover: float | None
    expected_arrival_days: float | None
    expected_shortfall_days: float | None
    stockout_probability: float | None
    risk_band: str | None
    confidence: str | None
    confidence_score: int
    arrival_pmf: dict[str, float]
    evidence: dict[str, object]
    contributions: dict[str, object]
    data_quality: dict[str, object]
    flags: list[str]
    inputs_hash: str
    reorder_point_reached: bool
