"""Demand estimation over covered sales days only."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from supplymind.modules.risk.constants import (
    HALF_LIFE_DAYS,
    INTERMITTENT_ZERO_FRACTION,
    LOOKBACK_DAYS,
    MIN_DEMAND_DAYS,
)
from supplymind.modules.risk.types import CoverageWindow, DailySalePoint, DemandEstimate


def build_covered_series(
    *,
    as_of: date,
    sales: tuple[DailySalePoint, ...],
    coverage: CoverageWindow | None,
    lookback_days: int = LOOKBACK_DAYS,
) -> list[tuple[date, float]]:
    if coverage is None:
        return []
    sales_map = {point.day: float(point.quantity) for point in sales}
    start = as_of - timedelta(days=lookback_days - 1)
    series: list[tuple[date, float]] = []
    day = start
    while day <= as_of:
        if coverage.covered_from <= day <= coverage.covered_to:
            series.append((day, sales_map.get(day, 0.0)))
        day += timedelta(days=1)
    return series


def estimate_demand(
    *,
    as_of: date,
    sales: tuple[DailySalePoint, ...],
    coverage: CoverageWindow | None,
    lookback_days: int = LOOKBACK_DAYS,
    half_life_days: float = HALF_LIFE_DAYS,
) -> DemandEstimate:
    series = build_covered_series(
        as_of=as_of,
        sales=sales,
        coverage=coverage,
        lookback_days=lookback_days,
    )
    values = [qty for _, qty in series]
    n = len(values)
    if n == 0:
        return DemandEstimate(
            mean=0.0,
            std=0.0,
            covered_days=0,
            zero_fraction=0.0,
            intermittent=False,
            status="insufficient",
            series=[],
        )
    zeros = sum(1 for qty in values if qty == 0.0)
    zero_fraction = zeros / n
    intermittent = zero_fraction >= INTERMITTENT_ZERO_FRACTION

    if n < MIN_DEMAND_DAYS:
        mean = sum(values) / n
        if n == 1:
            std = 0.0
        else:
            var = sum((x - mean) ** 2 for x in values) / (n - 1)
            std = var**0.5
        return DemandEstimate(
            mean=mean,
            std=std,
            covered_days=n,
            zero_fraction=zero_fraction,
            intermittent=intermittent,
            status="insufficient",
            series=values,
        )

    weights = [2 ** (-(as_of - day).days / half_life_days) for day, _ in series]
    weight_sum = sum(weights)
    mean = sum(weight * value for weight, value in zip(weights, values, strict=True)) / weight_sum
    var = (
        sum(weight * (value - mean) ** 2 for weight, value in zip(weights, values, strict=True))
        / weight_sum
    )
    return DemandEstimate(
        mean=mean,
        std=var**0.5,
        covered_days=n,
        zero_fraction=zero_fraction,
        intermittent=intermittent,
        status="ok",
        series=values,
    )


def decimal_qty(value: Decimal | float | int) -> float:
    return float(value)
