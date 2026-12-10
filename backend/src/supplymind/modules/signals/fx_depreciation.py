"""NGN depreciation against USD and FX→delay contribution helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal

from supplymind.modules.signals.fx_repository import FxRepository
from supplymind.modules.signals.models import FxRate


@dataclass(frozen=True, slots=True)
class DepreciationResult:
    delta_30: float
    rate_type: str
    start_rate: Decimal
    end_rate: Decimal
    start_observed_on: date
    end_observed_on: date
    stale: bool
    evidence_tier: str  # data_estimated | insufficient
    reason: str | None = None


@dataclass(frozen=True, slots=True)
class FxDelayResult:
    delta_fx_days: float
    beta: float | None
    beta_tier: str  # data_estimated | assumption_based | insufficient
    depreciation: DepreciationResult | None
    included: bool
    reason: str | None = None


def _stale_reason(depreciation: DepreciationResult | None) -> str | None:
    if depreciation is None:
        return None
    return depreciation.reason or "stale_or_insufficient_fx"


def is_stale(row: FxRate, *, now: datetime, staleness_hours: int) -> bool:
    fetched = row.fetched_at
    if fetched.tzinfo is None:
        # Treat naive as UTC-comparable by using now without tz conversion issues.
        age = now.replace(tzinfo=None) - fetched
    else:
        if now.tzinfo is None:
            age = now - fetched.replace(tzinfo=None)
        else:
            age = now - fetched
    return age > timedelta(hours=staleness_hours)


def compute_depreciation_30d(
    repo: FxRepository,
    *,
    as_of: date,
    rate_type: str,
    now: datetime,
    staleness_hours: int,
    window_days: int = 30,
) -> DepreciationResult:
    end_row = repo.on_or_before(as_of, rate_type=rate_type)
    if end_row is None:
        return DepreciationResult(
            delta_30=0.0,
            rate_type=rate_type,
            start_rate=Decimal("0"),
            end_rate=Decimal("0"),
            start_observed_on=as_of,
            end_observed_on=as_of,
            stale=True,
            evidence_tier="insufficient",
            reason="missing_end_rate",
        )
    start_target = as_of - timedelta(days=window_days)
    start_row = repo.on_or_before(start_target, rate_type=rate_type)
    if start_row is None:
        return DepreciationResult(
            delta_30=0.0,
            rate_type=rate_type,
            start_rate=Decimal("0"),
            end_rate=end_row.rate,
            start_observed_on=start_target,
            end_observed_on=end_row.observed_on,
            stale=is_stale(end_row, now=now, staleness_hours=staleness_hours),
            evidence_tier="insufficient",
            reason="missing_start_rate",
        )
    if start_row.rate_type != end_row.rate_type:
        return DepreciationResult(
            delta_30=0.0,
            rate_type=rate_type,
            start_rate=start_row.rate,
            end_rate=end_row.rate,
            start_observed_on=start_row.observed_on,
            end_observed_on=end_row.observed_on,
            stale=True,
            evidence_tier="insufficient",
            reason="rate_type_mismatch",
        )
    start = float(start_row.rate)
    end = float(end_row.rate)
    if start <= 0:
        return DepreciationResult(
            delta_30=0.0,
            rate_type=rate_type,
            start_rate=start_row.rate,
            end_rate=end_row.rate,
            start_observed_on=start_row.observed_on,
            end_observed_on=end_row.observed_on,
            stale=is_stale(end_row, now=now, staleness_hours=staleness_hours),
            evidence_tier="insufficient",
            reason="non_positive_start_rate",
        )
    # Positive Δ30 means more NGN per USD → NGN depreciation.
    delta = (end - start) / start
    stale = is_stale(end_row, now=now, staleness_hours=staleness_hours)
    return DepreciationResult(
        delta_30=delta,
        rate_type=rate_type,
        start_rate=start_row.rate,
        end_rate=end_row.rate,
        start_observed_on=start_row.observed_on,
        end_observed_on=end_row.observed_on,
        stale=stale,
        evidence_tier="insufficient" if stale else "data_estimated",
        reason="stale_fx" if stale else None,
    )


def fx_arrival_delay(
    *,
    imports_goods: bool,
    depreciation: DepreciationResult | None,
    beta: Decimal | None,
    beta_tier: str,
) -> FxDelayResult:
    if not imports_goods:
        return FxDelayResult(
            delta_fx_days=0.0,
            beta=None if beta is None else float(beta),
            beta_tier="insufficient",
            depreciation=depreciation,
            included=False,
            reason="vendor_not_importing",
        )
    if depreciation is None or depreciation.evidence_tier == "insufficient" or depreciation.stale:
        return FxDelayResult(
            delta_fx_days=0.0,
            beta=None if beta is None else float(beta),
            beta_tier=beta_tier,
            depreciation=depreciation,
            included=False,
            reason=_stale_reason(depreciation),
        )
    if beta is None or beta_tier == "insufficient":
        return FxDelayResult(
            delta_fx_days=0.0,
            beta=None,
            beta_tier="insufficient",
            depreciation=depreciation,
            included=False,
            reason="beta_not_configured",
        )
    delay = float(beta) * max(0.0, depreciation.delta_30)
    return FxDelayResult(
        delta_fx_days=delay,
        beta=float(beta),
        beta_tier=beta_tier,
        depreciation=depreciation,
        included=True,
        reason=None,
    )
