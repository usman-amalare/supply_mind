"""Estimate β for FX→lateness only when evidence and placebo refutation pass.

Does not use dowhy/pgmpy: exact requirements are a simple regression plus a
shuffled-FX placebo. See docs/DECISIONS.md D-026.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from supplymind.modules.risk.types import DeliveredOrderObservation
from supplymind.modules.signals.fx_repository import FxRepository

FX_BETA_MIN_ORDERS = 15
PLACEBO_SEED = 42


@dataclass(frozen=True, slots=True)
class BetaEstimateResult:
    beta: Decimal | None
    evidence_tier: str  # data_estimated | assumption_based | insufficient
    n_orders: int
    reason: str | None = None
    slope: float | None = None
    placebo_slope: float | None = None


def _lateness_days(order: DeliveredOrderObservation) -> int:
    return (order.actual_delivery_date - order.expected_date).days


def _delta_at(
    repo: FxRepository,
    *,
    on_date: date,
    rate_type: str,
    window_days: int = 30,
) -> float | None:
    end = repo.on_or_before(on_date, rate_type=rate_type)
    start = repo.on_or_before(on_date - timedelta(days=window_days), rate_type=rate_type)
    if end is None or start is None or float(start.rate) <= 0:
        return None
    return (float(end.rate) - float(start.rate)) / float(start.rate)


def _ols_slope(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 2:
        return None
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    var_x = sum((x - mean_x) ** 2 for x in xs)
    if var_x <= 0:
        return None
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys, strict=True))
    return cov / var_x


def estimate_fx_beta(
    *,
    repo: FxRepository,
    delivered_import_orders: tuple[DeliveredOrderObservation, ...],
    rate_type: str,
    configured_beta: Decimal | None,
) -> BetaEstimateResult:
    n = len(delivered_import_orders)
    if n < FX_BETA_MIN_ORDERS:
        if configured_beta is not None:
            return BetaEstimateResult(
                beta=configured_beta,
                evidence_tier="assumption_based",
                n_orders=n,
                reason="owner_configured_beta",
            )
        return BetaEstimateResult(
            beta=None,
            evidence_tier="insufficient",
            n_orders=n,
            reason="fewer_than_min_import_orders",
        )

    xs: list[float] = []
    ys: list[float] = []
    for order in delivered_import_orders:
        # Lag FX by a few days relative to expected delivery.
        delta = _delta_at(
            repo,
            on_date=order.expected_date - timedelta(days=7),
            rate_type=rate_type,
        )
        if delta is None:
            continue
        xs.append(delta)
        ys.append(float(_lateness_days(order)))

    if len(xs) < FX_BETA_MIN_ORDERS:
        if configured_beta is not None:
            return BetaEstimateResult(
                beta=configured_beta,
                evidence_tier="assumption_based",
                n_orders=n,
                reason="insufficient_paired_fx_history",
            )
        return BetaEstimateResult(
            beta=None,
            evidence_tier="insufficient",
            n_orders=n,
            reason="insufficient_paired_fx_history",
        )

    slope = _ols_slope(xs, ys)
    if slope is None or slope < 0:
        if configured_beta is not None:
            return BetaEstimateResult(
                beta=configured_beta,
                evidence_tier="assumption_based",
                n_orders=n,
                reason="non_positive_slope",
                slope=slope,
            )
        return BetaEstimateResult(
            beta=None,
            evidence_tier="insufficient",
            n_orders=n,
            reason="non_positive_slope",
            slope=slope,
        )

    # Placebo: shuffle FX values with a fixed seed and require real |slope| > placebo.
    shuffled = list(xs)
    # Deterministic shuffle without importing random module state globally.
    for i in range(len(shuffled) - 1, 0, -1):
        j = (PLACEBO_SEED * (i + 1) * 1103515245 + 12345) % (i + 1)
        shuffled[i], shuffled[j] = shuffled[j], shuffled[i]
    placebo = _ols_slope(shuffled, ys)
    if placebo is None or abs(slope) <= abs(placebo):
        if configured_beta is not None:
            return BetaEstimateResult(
                beta=configured_beta,
                evidence_tier="assumption_based",
                n_orders=n,
                reason="placebo_not_refuted",
                slope=slope,
                placebo_slope=placebo,
            )
        return BetaEstimateResult(
            beta=None,
            evidence_tier="insufficient",
            n_orders=n,
            reason="placebo_not_refuted",
            slope=slope,
            placebo_slope=placebo,
        )

    return BetaEstimateResult(
        beta=Decimal(str(round(slope, 6))),
        evidence_tier="data_estimated",
        n_orders=n,
        slope=slope,
        placebo_slope=placebo,
    )
