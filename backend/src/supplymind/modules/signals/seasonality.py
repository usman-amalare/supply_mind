"""Versioned Nigerian seasonality calendar. Identifies events; never invents demand multipliers."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

_DATA_PATH = Path(__file__).resolve().parent / "data" / "nigeria_seasonal_events_v1.json"


@dataclass(frozen=True, slots=True)
class SeasonalEventOccurrence:
    code: str
    name: str
    region: str
    starts_on: date
    ends_on: date
    needs_verification: bool
    source_note: str
    rule_note: str | None = None


@dataclass(frozen=True, slots=True)
class SeasonalDataset:
    dataset_version: str
    events: tuple[SeasonalEventOccurrence, ...]
    update_procedure: str


def _parse_event(raw: dict[str, object]) -> SeasonalEventOccurrence:
    rule = raw.get("rule_note")
    return SeasonalEventOccurrence(
        code=str(raw["code"]),
        name=str(raw["name"]),
        region=str(raw["region"]),
        starts_on=date.fromisoformat(str(raw["starts_on"])),
        ends_on=date.fromisoformat(str(raw["ends_on"])),
        needs_verification=bool(raw["needs_verification"]),
        source_note=str(raw["source_note"]),
        rule_note=None if rule is None else str(rule),
    )


@lru_cache(maxsize=1)
def load_seasonal_dataset() -> SeasonalDataset:
    payload = json.loads(_DATA_PATH.read_text(encoding="utf-8"))
    events = tuple(_parse_event(item) for item in payload["events"])
    for event in events:
        if event.ends_on < event.starts_on:
            raise ValueError(
                f"invalid event range for {event.code}: {event.starts_on}/{event.ends_on}"
            )
    return SeasonalDataset(
        dataset_version=str(payload["dataset_version"]),
        events=events,
        update_procedure=str(payload["update_procedure"]),
    )


def events_overlapping(
    start: date,
    end: date,
    *,
    include_unverified: bool = True,
    region: str | None = None,
    dataset: SeasonalDataset | None = None,
) -> list[SeasonalEventOccurrence]:
    """Return events whose inclusive date range overlaps [start, end] inclusive.

    Half-open callers should pass end = last_included_day. An event ending on `start`
    or starting on `end` is included. Empty when start > end.
    """
    if start > end:
        return []
    source = dataset if dataset is not None else load_seasonal_dataset()
    matches: list[SeasonalEventOccurrence] = []
    for event in source.events:
        if not include_unverified and event.needs_verification:
            continue
        if region is not None:
            # NG includes national and state (NG-*) occurrences used by Nigerian workspaces.
            if region == "NG":
                if not event.region.startswith("NG"):
                    continue
            elif event.region != region:
                continue
        # Inclusive overlap: event.starts_on <= end and event.ends_on >= start
        if event.starts_on <= end and event.ends_on >= start:
            matches.append(event)
    return matches


def prior_occurrences(
    code: str,
    before: date,
    *,
    include_unverified: bool = False,
    dataset: SeasonalDataset | None = None,
) -> list[SeasonalEventOccurrence]:
    source = dataset if dataset is not None else load_seasonal_dataset()
    prior = [
        event
        for event in source.events
        if event.code == code
        and event.ends_on < before
        and (include_unverified or not event.needs_verification)
    ]
    prior.sort(key=lambda item: item.starts_on, reverse=True)
    return prior
