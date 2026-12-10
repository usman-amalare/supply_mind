"""Seasonality calendar boundaries and historical uplift."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from supplymind.modules.risk.types import CoverageWindow, DailySalePoint
from supplymind.modules.signals.seasonality import (
    SeasonalDataset,
    SeasonalEventOccurrence,
    events_overlapping,
    load_seasonal_dataset,
)
from supplymind.modules.signals.uplift import combine_seasonality_multiplier, uplift_for_event


def test_dataset_loads_with_cited_2026_2028_lunar_events() -> None:
    dataset = load_seasonal_dataset()
    assert dataset.dataset_version == "nigeria_seasonal_events_v1"
    codes_by_year: dict[int, set[str]] = {2026: set(), 2027: set(), 2028: set()}
    for event in dataset.events:
        for year in codes_by_year:
            if event.starts_on.year == year or event.ends_on.year == year:
                codes_by_year[year].add(event.code)
    for year in (2026, 2027, 2028):
        assert "ramadan" in codes_by_year[year]
        assert "eid_fitr" in codes_by_year[year]
        assert "eid_adha" in codes_by_year[year]
    eid_2026 = [e for e in dataset.events if e.code == "eid_fitr" and e.starts_on.year == 2026][0]
    assert eid_2026.needs_verification is False
    eid_2027 = [e for e in dataset.events if e.code == "eid_fitr" and e.starts_on.year == 2027][0]
    assert eid_2027.needs_verification is True


def test_inclusive_boundaries_and_exclusive_outside() -> None:
    events = (
        SeasonalEventOccurrence(
            code="demo",
            name="Demo",
            region="NG",
            starts_on=date(2026, 5, 1),
            ends_on=date(2026, 5, 3),
            needs_verification=False,
            source_note="test",
        ),
    )
    dataset = SeasonalDataset("t", events, "n/a")
    assert len(events_overlapping(date(2026, 5, 1), date(2026, 5, 1), dataset=dataset)) == 1
    assert len(events_overlapping(date(2026, 5, 3), date(2026, 5, 3), dataset=dataset)) == 1
    assert len(events_overlapping(date(2026, 4, 30), date(2026, 4, 30), dataset=dataset)) == 0
    assert len(events_overlapping(date(2026, 5, 4), date(2026, 5, 4), dataset=dataset)) == 0


def test_multi_day_year_rollover_and_multi_year_span() -> None:
    dataset = load_seasonal_dataset()
    hits = events_overlapping(date(2026, 12, 20), date(2027, 1, 5), dataset=dataset)
    assert any(e.code == "christmas_new_year" for e in hits)
    assert any(e.starts_on.year == 2026 and e.ends_on.year == 2027 for e in hits)


def test_overlapping_events_and_unverified_filter() -> None:
    dataset = load_seasonal_dataset()
    all_hits = events_overlapping(
        date(2027, 3, 10), date(2027, 3, 11), include_unverified=True, dataset=dataset
    )
    verified = events_overlapping(
        date(2027, 3, 10), date(2027, 3, 11), include_unverified=False, dataset=dataset
    )
    assert any(e.code == "eid_fitr" and e.needs_verification for e in all_hits)
    assert not any(e.code == "eid_fitr" for e in verified)


def test_empty_when_start_after_end() -> None:
    assert events_overlapping(date(2026, 6, 2), date(2026, 6, 1)) == []


def test_historical_uplift_shrinkage_and_insufficient() -> None:
    # Prior christmas_new_year 2025-12-15..2026-01-07 with elevated sales.
    prior_start = date(2025, 12, 15)
    prior_end = date(2026, 1, 7)
    length = (prior_end - prior_start).days + 1
    baseline_end = prior_start - timedelta(days=1)
    baseline_start = baseline_end - timedelta(days=length - 1)
    sales: list[DailySalePoint] = []
    day = baseline_start
    while day <= prior_end:
        qty = Decimal("20") if prior_start <= day <= prior_end else Decimal("10")
        sales.append(DailySalePoint(day=day, quantity=qty))
        day += timedelta(days=1)
    coverage = CoverageWindow(covered_from=baseline_start, covered_to=prior_end)
    event = SeasonalEventOccurrence(
        code="christmas_new_year",
        name="X",
        region="NG",
        starts_on=date(2026, 12, 15),
        ends_on=date(2027, 1, 7),
        needs_verification=False,
        source_note="test",
    )
    # Inject a prior occurrence into a tiny dataset used only via prior_occurrences on real data:
    # uplift_for_event uses prior_occurrences from the loaded dataset which includes 2025-26 window.
    estimate = uplift_for_event(event, sales=tuple(sales), coverage=coverage, shrink_k=2.0)
    assert estimate.evidence_tier == "data_estimated"
    assert estimate.n_prior >= 1
    # raw ratio 2.0, n=1, k=2 → weight=1/3 → m=1+(2-1)/3=4/3
    assert estimate.multiplier == pytest.approx(4.0 / 3.0, rel=1e-6)

    missing = uplift_for_event(
        SeasonalEventOccurrence(
            code="never_seen_code",
            name="Y",
            region="NG",
            starts_on=date(2026, 6, 1),
            ends_on=date(2026, 6, 2),
            needs_verification=False,
            source_note="t",
        ),
        sales=tuple(sales),
        coverage=coverage,
    )
    assert missing.evidence_tier == "insufficient"
    assert missing.multiplier == 1.0

    combined = combine_seasonality_multiplier([], sales=tuple(sales), coverage=coverage)
    assert combined.evidence_tier == "not_applicable"
    assert combined.multiplier == 1.0
