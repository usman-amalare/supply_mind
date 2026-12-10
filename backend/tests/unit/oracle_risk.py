"""Independent reimplementation of Section 10.4 for oracle checks.

This module deliberately duplicates formulas from the product engine so tests
do not merely call the same function under a second name.
"""

from __future__ import annotations

from scipy.stats import norm  # type: ignore[import-untyped]


def oracle_ewma_mean(values: list[float], ages: list[int], half_life: float) -> float:
    weights = [2 ** (-age / half_life) for age in ages]
    total = sum(weights)
    return sum(w * x for w, x in zip(weights, values, strict=True)) / total


def oracle_stockout(
    *,
    stock: float,
    demand_mean: float,
    demand_std: float,
    arrival_weights: dict[int, float],
) -> float:
    total = 0.0
    for days, weight in arrival_weights.items():
        mu = demand_mean * days
        sigma = demand_std * (days**0.5)
        if sigma <= 0.0:
            p = 1.0 if mu >= stock else 0.0
        else:
            p = float(norm.sf(stock, loc=mu, scale=sigma))
        total += weight * p
    return min(1.0, max(0.0, total))
