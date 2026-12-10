"""Replenishment arrival-time distribution A."""

from __future__ import annotations

from collections import Counter
from datetime import date

from supplymind.modules.risk.constants import VENDOR_EVIDENCE_MIN
from supplymind.modules.risk.types import (
    DeliveredOrderObservation,
    DiscretePmf,
    OpenOrderObservation,
)


def _normalize(counter: Counter[int]) -> DiscretePmf:
    total = sum(counter.values())
    if total <= 0:
        return DiscretePmf(weights={0: 1.0})
    return DiscretePmf(weights={day: count / total for day, count in sorted(counter.items())})


def empirical_lead_times(orders: tuple[DeliveredOrderObservation, ...]) -> DiscretePmf:
    counter: Counter[int] = Counter()
    for order in orders:
        lead = (order.actual_delivery_date - order.order_date).days
        counter[max(0, lead)] += 1
    return _normalize(counter)


def empirical_lateness(orders: tuple[DeliveredOrderObservation, ...]) -> DiscretePmf:
    counter: Counter[int] = Counter()
    for order in orders:
        delta = (order.actual_delivery_date - order.expected_date).days
        counter[delta] += 1
    return _normalize(counter)


def shift_pmf(pmf: DiscretePmf, shift: int) -> DiscretePmf:
    return DiscretePmf(weights={day + shift: weight for day, weight in pmf.weights.items()})


def arrival_distribution(
    *,
    as_of: date,
    open_orders: tuple[OpenOrderObservation, ...],
    delivered_orders: tuple[DeliveredOrderObservation, ...],
    typical_lead_time_days: int | None,
    force_on_time: bool = False,
) -> tuple[DiscretePmf | None, dict[str, object]]:
    """Return (pmf, meta). pmf is None when arrival cannot be formed.

    When ``force_on_time`` is True, lateness δ = 0 and new-order lead uses the
    typical point mass (vendor reliability neutral / disabled).
    """
    n_vendor = len(delivered_orders)
    meta: dict[str, object] = {
        "n_vendor": n_vendor,
        "vendor_evidence_sufficient": n_vendor >= VENDOR_EVIDENCE_MIN,
        "force_on_time": force_on_time,
    }
    outstanding = tuple(order for order in open_orders if order.qty_outstanding > 0)
    if outstanding:
        earliest = min(order.expected_date for order in outstanding)
        e = max(0, (earliest - as_of).days)
        meta["mode"] = "open_order"
        meta["expected_days_from_as_of"] = e
        if not force_on_time and n_vendor >= VENDOR_EVIDENCE_MIN:
            lateness = empirical_lateness(delivered_orders)
            meta["lateness_source"] = "empirical"
            return shift_pmf(lateness, e), meta
        meta["lateness_source"] = "assumed_on_time"
        return DiscretePmf(weights={e: 1.0}), meta

    meta["mode"] = "new_order"
    if not force_on_time and n_vendor >= VENDOR_EVIDENCE_MIN:
        meta["lead_source"] = "empirical"
        return empirical_lead_times(delivered_orders), meta
    if typical_lead_time_days is None:
        meta["lead_source"] = "missing"
        return None, meta
    meta["lead_source"] = "typical_lead_time_days"
    return DiscretePmf(weights={max(0, int(typical_lead_time_days)): 1.0}), meta
