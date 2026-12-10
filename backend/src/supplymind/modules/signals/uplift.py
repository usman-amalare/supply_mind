"""Product-specific historical seasonality uplift (Section 11.3). Never hand-picked multipliers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from supplymind.modules.risk.types import CoverageWindow, DailySalePoint
from supplymind.modules.signals.seasonality import (
    SeasonalEventOccurrence,
    prior_occurrences,
)


@dataclass(frozen=True, slots=True)
class EventUpliftEstimate:
    code: str
    occurrence_starts_on: date
    multiplier: float
    evidence_tier: str  # data_estimated | insufficient
    n_prior: int
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class SeasonalityMultiplierResult:
    multiplier: float
    evidence_tier: str  # data_estimated | insufficient | not_applicable
    events: tuple[EventUpliftEstimate, ...]
    reason: str | None = None


def _mean_daily(
    *,
    start: date,
    end: date,
    sales: dict[date, Decimal],
    coverage: CoverageWindow | None,
) -> float | None:
    if coverage is None or start > end:
        return None
    total = 0.0
    days = 0
    day = start
    while day <= end:
        if coverage.covered_from <= day <= coverage.covered_to:
            total += float(sales.get(day, Decimal("0")))
            days += 1
        day += timedelta(days=1)
    if days == 0:
        return None
    return total / days


def uplift_for_event(
    event: SeasonalEventOccurrence,
    *,
    sales: tuple[DailySalePoint, ...],
    coverage: CoverageWindow | None,
    shrink_k: float = 2.0,
) -> EventUpliftEstimate:
    """Estimate m from prior occurrences of the same code; shrink toward 1 by n/(n+k)."""
    sales_map = {point.day: point.quantity for point in sales}
    priors = prior_occurrences(event.code, before=event.starts_on, include_unverified=False)
    ratios: list[float] = []
    for prior in priors:
        length = (prior.ends_on - prior.starts_on).days + 1
        baseline_end = prior.starts_on - timedelta(days=1)
        baseline_start = baseline_end - timedelta(days=length - 1)
        event_mean = _mean_daily(
            start=prior.starts_on,
            end=prior.ends_on,
            sales=sales_map,
            coverage=coverage,
        )
        baseline_mean = _mean_daily(
            start=baseline_start,
            end=baseline_end,
            sales=sales_map,
            coverage=coverage,
        )
        if event_mean is None or baseline_mean is None or baseline_mean <= 0:
            continue
        ratios.append(event_mean / baseline_mean)
    n = len(ratios)
    if n == 0:
        return EventUpliftEstimate(
            code=event.code,
            occurrence_starts_on=event.starts_on,
            multiplier=1.0,
            evidence_tier="insufficient",
            n_prior=0,
            reason="no_covered_prior_occurrence",
        )
    raw = sum(ratios) / n
    weight = n / (n + shrink_k)
    multiplier = 1.0 + weight * (raw - 1.0)
    return EventUpliftEstimate(
        code=event.code,
        occurrence_starts_on=event.starts_on,
        multiplier=multiplier,
        evidence_tier="data_estimated",
        n_prior=n,
    )


def combine_seasonality_multiplier(
    overlapping: list[SeasonalEventOccurrence],
    *,
    sales: tuple[DailySalePoint, ...],
    coverage: CoverageWindow | None,
    shrink_k: float = 2.0,
) -> SeasonalityMultiplierResult:
    if not overlapping:
        return SeasonalityMultiplierResult(
            multiplier=1.0,
            evidence_tier="not_applicable",
            events=(),
            reason="no_overlapping_events",
        )
    estimates = [
        uplift_for_event(event, sales=sales, coverage=coverage, shrink_k=shrink_k)
        for event in overlapping
    ]
    # Product of per-event multipliers. Insufficient events keep m=1 and do not invent uplift.
    multiplier = 1.0
    for estimate in estimates:
        multiplier *= estimate.multiplier
    if any(item.evidence_tier == "data_estimated" for item in estimates):
        tier = "data_estimated"
        reason = None
    else:
        tier = "insufficient"
        reason = "event_upcoming_uplift_unknown"
    return SeasonalityMultiplierResult(
        multiplier=multiplier,
        evidence_tier=tier,
        events=tuple(estimates),
        reason=reason,
    )
