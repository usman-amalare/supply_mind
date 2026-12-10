"""Section 10.4 stock-out probability."""

from __future__ import annotations

from scipy.stats import norm  # type: ignore[import-untyped]

from supplymind.modules.risk.types import DiscretePmf


def demand_exceeds_stock_probability(
    *,
    days: int,
    stock: float,
    demand_mean: float,
    demand_std: float,
) -> float:
    """P(D(a) >= S) for Normal(d̂·a, σ̂²·a), or step function when σ=0."""
    mu = demand_mean * days
    if days < 0:
        days = 0
        mu = 0.0
    sigma = demand_std * (days**0.5)
    if sigma <= 0.0:
        return 1.0 if mu >= stock else 0.0
    return float(norm.sf(stock, loc=mu, scale=sigma))


def stockout_probability(
    *,
    stock: float,
    demand_mean: float,
    demand_std: float,
    arrival: DiscretePmf,
) -> float:
    total = 0.0
    for day, weight in arrival.weights.items():
        total += weight * demand_exceeds_stock_probability(
            days=day,
            stock=stock,
            demand_mean=demand_mean,
            demand_std=demand_std,
        )
    # Numerical hygiene
    if total < 0.0:
        return 0.0
    if total > 1.0:
        return 1.0
    return total


def risk_band_for(probability: float, thresholds: dict[str, float]) -> str:
    medium = float(thresholds.get("medium", 0.25))
    high = float(thresholds.get("high", 0.50))
    critical = float(thresholds.get("critical", 0.80))
    if probability < medium:
        return "low"
    if probability < high:
        return "medium"
    if probability < critical:
        return "high"
    return "critical"
