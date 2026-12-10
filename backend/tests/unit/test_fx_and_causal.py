"""FX validation, staleness, beta/placebo, and exact Shapley reconciliation."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest

from supplymind.modules.risk.causal import exact_shapley, resolve_causal_context
from supplymind.modules.risk.engine import assess
from supplymind.modules.risk.types import (
    CoverageWindow,
    DailySalePoint,
    DeliveredOrderObservation,
    FxDelayInput,
    FxDepreciationSnapshot,
    OpenOrderObservation,
    RiskInputs,
)
from supplymind.modules.signals.fx_beta import estimate_fx_beta
from supplymind.modules.signals.fx_cbn import CbnNfemFxProvider, FxProviderError, parse_cbn_ratedate
from supplymind.modules.signals.fx_depreciation import (
    DepreciationResult,
    fx_arrival_delay,
    is_stale,
)
from supplymind.modules.signals.models import FxRate

AS_OF = date(2026, 6, 30)
NOW = datetime(2026, 6, 30, 12, 0, tzinfo=UTC)
WS = uuid4()
PRODUCT = uuid4()
VENDOR = uuid4()
THRESHOLDS = {"medium": 0.25, "high": 0.50, "critical": 0.80}


def _sales(qty: float = 5.0, days: int = 56) -> tuple[DailySalePoint, ...]:
    return tuple(
        DailySalePoint(day=AS_OF - timedelta(days=i), quantity=Decimal(str(qty)))
        for i in range(days)
    )


def _coverage(days: int = 56) -> CoverageWindow:
    return CoverageWindow(covered_from=AS_OF - timedelta(days=days - 1), covered_to=AS_OF)


def test_parse_cbn_ratedate() -> None:
    assert parse_cbn_ratedate("December-09-2026") == date(2026, 12, 9)


def test_cbn_provider_validates_response() -> None:
    payload = [
        {
            "id": 1,
            "ratedate": "December-09-2026",
            "weightedAvgRate": "1393.6736",
        }
    ]

    def handler(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    obs = CbnNfemFxProvider(client=client).get_rate("USD/NGN")
    assert obs.rate == Decimal("1393.6736")
    assert obs.rate_type == "official_nfem"
    assert obs.observed_on == date(2026, 12, 9)
    assert obs.source == "cbn_nfem"

    with pytest.raises(FxProviderError):
        CbnNfemFxProvider(client=client).get_rate("EUR/NGN")


def test_cbn_provider_rejects_bad_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        del request
        return httpx.Response(200, json={"not": "a list"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(FxProviderError):
        CbnNfemFxProvider(client=client).get_rate("USD/NGN")


def test_is_stale_threshold() -> None:
    row = FxRate(
        pair="USD/NGN",
        rate=Decimal("1400"),
        rate_type="official_nfem",
        observed_on=date(2026, 6, 28),
        source="manual",
        fetched_at=NOW - timedelta(hours=49),
    )
    assert is_stale(row, now=NOW, staleness_hours=48) is True
    row.fetched_at = NOW - timedelta(hours=47)
    assert is_stale(row, now=NOW, staleness_hours=48) is False


def test_fx_delay_excludes_domestic_and_stale() -> None:
    dep = DepreciationResult(
        delta_30=0.1,
        rate_type="official_nfem",
        start_rate=Decimal("1000"),
        end_rate=Decimal("1100"),
        start_observed_on=AS_OF - timedelta(days=30),
        end_observed_on=AS_OF,
        stale=False,
        evidence_tier="data_estimated",
    )
    domestic = fx_arrival_delay(
        imports_goods=False,
        depreciation=dep,
        beta=Decimal("10"),
        beta_tier="assumption_based",
    )
    assert domestic.included is False
    assert domestic.delta_fx_days == 0.0

    stale = DepreciationResult(
        delta_30=0.1,
        rate_type="official_nfem",
        start_rate=Decimal("1000"),
        end_rate=Decimal("1100"),
        start_observed_on=AS_OF - timedelta(days=30),
        end_observed_on=AS_OF,
        stale=True,
        evidence_tier="insufficient",
        reason="stale_fx",
    )
    excluded = fx_arrival_delay(
        imports_goods=True,
        depreciation=stale,
        beta=Decimal("10"),
        beta_tier="assumption_based",
    )
    assert excluded.included is False

    ok = fx_arrival_delay(
        imports_goods=True,
        depreciation=dep,
        beta=Decimal("10"),
        beta_tier="assumption_based",
    )
    assert ok.included is True
    assert ok.delta_fx_days == pytest.approx(1.0)


def test_beta_requires_evidence_or_owner_assumption() -> None:
    class _EmptyRepo:
        def on_or_before(self, *args: object, **kwargs: object) -> None:
            del args, kwargs
            return None

    few = tuple(
        DeliveredOrderObservation(
            order_date=AS_OF - timedelta(days=40),
            expected_date=AS_OF - timedelta(days=30),
            actual_delivery_date=AS_OF - timedelta(days=28),
        )
        for _ in range(5)
    )
    result = estimate_fx_beta(
        repo=_EmptyRepo(),  # type: ignore[arg-type]
        delivered_import_orders=few,
        rate_type="official_nfem",
        configured_beta=None,
    )
    assert result.evidence_tier == "insufficient"

    assumed = estimate_fx_beta(
        repo=_EmptyRepo(),  # type: ignore[arg-type]
        delivered_import_orders=few,
        rate_type="official_nfem",
        configured_beta=Decimal("2.5"),
    )
    assert assumed.evidence_tier == "assumption_based"
    assert assumed.beta == Decimal("2.5")


def test_shapley_reconciles_and_disabling_changes_risk() -> None:
    sales = _sales(8)
    delivered = tuple(
        DeliveredOrderObservation(
            order_date=AS_OF - timedelta(days=40 + i),
            expected_date=AS_OF - timedelta(days=30 + i),
            actual_delivery_date=AS_OF - timedelta(days=25 + i),  # late by 5
        )
        for i in range(5)
    )
    base = RiskInputs(
        product_id=PRODUCT,
        workspace_id=WS,
        as_of=AS_OF,
        stock=Decimal("30"),
        reorder_threshold=Decimal("0"),
        sales=sales,
        coverage=_coverage(),
        primary_vendor_id=VENDOR,
        typical_lead_time_days=7,
        delivered_orders=delivered,
        open_orders=(
            OpenOrderObservation(
                expected_date=AS_OF + timedelta(days=3), qty_outstanding=Decimal("10")
            ),
        ),
        last_stock_adjustment_at=NOW,
        alert_thresholds=THRESHOLDS,
        enabled_risk_factors=("vendor_reliability",),
        imports_goods=False,
    )
    enabled = assess(base, now=NOW)
    disabled = assess(replace(base, enabled_risk_factors=()), now=NOW)
    assert enabled.stockout_probability is not None
    assert disabled.stockout_probability is not None
    assert enabled.stockout_probability != disabled.stockout_probability

    ctx = resolve_causal_context(base)
    contrib = exact_shapley(
        base,
        ctx,
        demand_mean=8.0,
        demand_std=0.0,
        stock=30.0,
    )
    recon = float(contrib["reconciliation"])  # type: ignore[arg-type]
    risk_all = float(contrib["risk_all"])  # type: ignore[arg-type]
    assert recon == pytest.approx(risk_all, abs=1e-9)
    assert contrib["method"] == "exact_shapley"
    assert contrib["stock_position"] is not None


def test_seasonality_factor_changes_multiplier_when_history_exists() -> None:
    # Build sales with prior christmas uplift in loaded calendar (2025-12-15..2026-01-07).
    points: list[DailySalePoint] = []
    start = date(2025, 11, 1)
    day = start
    while day <= AS_OF:
        in_event = date(2025, 12, 15) <= day <= date(2026, 1, 7)
        points.append(DailySalePoint(day=day, quantity=Decimal("20" if in_event else "10")))
        day += timedelta(days=1)
    # Evaluate near Christmas 2026 so overlapping uses the 2026-27 window.
    as_of = date(2026, 12, 20)
    now = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)
    recent = tuple(p for p in points if p.day >= as_of - timedelta(days=55) and p.day <= as_of)
    # Extend flat recent demand if needed
    if len(recent) < 56:
        recent = tuple(
            DailySalePoint(day=as_of - timedelta(days=i), quantity=Decimal("10")) for i in range(56)
        )
    inputs = RiskInputs(
        product_id=PRODUCT,
        workspace_id=WS,
        as_of=as_of,
        stock=Decimal("200"),
        reorder_threshold=Decimal("0"),
        sales=recent,
        coverage=CoverageWindow(covered_from=start, covered_to=as_of),
        primary_vendor_id=VENDOR,
        typical_lead_time_days=7,
        delivered_orders=(),
        open_orders=(),
        last_stock_adjustment_at=now,
        alert_thresholds=THRESHOLDS,
        enabled_risk_factors=("seasonality",),
        seasonality_sales=tuple(points),
    )
    result = assess(inputs, now=now)
    assert result.result_status == "ok"
    assert result.evidence["seasonality_multiplier"] != 1.0
    assert result.contributions["seasonality"] is not None


def test_stale_fx_excluded_from_contributions() -> None:
    inputs = RiskInputs(
        product_id=PRODUCT,
        workspace_id=WS,
        as_of=AS_OF,
        stock=Decimal("40"),
        reorder_threshold=Decimal("0"),
        sales=_sales(),
        coverage=_coverage(),
        primary_vendor_id=VENDOR,
        typical_lead_time_days=7,
        delivered_orders=(),
        open_orders=(),
        last_stock_adjustment_at=NOW,
        alert_thresholds=THRESHOLDS,
        enabled_risk_factors=("fx_rate",),
        imports_goods=True,
        fx_delay=FxDelayInput(
            delta_fx_days=0.0,
            beta=2.0,
            beta_tier="assumption_based",
            included=False,
            reason="stale_fx",
            depreciation=FxDepreciationSnapshot(
                delta_30=0.05,
                rate_type="official_nfem",
                stale=True,
                reason="stale_fx",
            ),
        ),
    )
    result = assess(inputs, now=NOW)
    assert result.contributions["fx_rate"] is None
    excluded = result.contributions["excluded"]
    assert isinstance(excluded, list)
    assert any(item.get("id") == "fx_rate" for item in excluded)  # type: ignore[union-attr]
