"""Persistence for global FX observations (no workspace_id)."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from supplymind.modules.signals.fx_types import FxObservation
from supplymind.modules.signals.models import FxRate


class FxRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_observation(self, observation: FxObservation) -> FxRate:
        row = FxRate(
            pair=observation.pair,
            rate=observation.rate,
            rate_type=observation.rate_type,
            observed_on=observation.observed_on,
            source=observation.source,
            fetched_at=observation.fetched_at,
            raw_ref=observation.raw_ref,
        )
        self._session.add(row)
        return row

    def latest(
        self,
        *,
        pair: str = "USD/NGN",
        rate_type: str | None = None,
        source: str | None = None,
    ) -> FxRate | None:
        stmt = select(FxRate).where(FxRate.pair == pair)
        if rate_type is not None:
            stmt = stmt.where(FxRate.rate_type == rate_type)
        if source is not None:
            stmt = stmt.where(FxRate.source == source)
        stmt = stmt.order_by(FxRate.observed_on.desc(), FxRate.fetched_at.desc()).limit(1)
        return self._session.scalar(stmt)

    def on_or_before(
        self,
        on_date: date,
        *,
        pair: str = "USD/NGN",
        rate_type: str,
    ) -> FxRate | None:
        stmt = (
            select(FxRate)
            .where(
                FxRate.pair == pair,
                FxRate.rate_type == rate_type,
                FxRate.observed_on <= on_date,
            )
            .order_by(FxRate.observed_on.desc(), FxRate.fetched_at.desc())
            .limit(1)
        )
        return self._session.scalar(stmt)

    def get_by_observation(
        self,
        *,
        pair: str,
        rate_type: str,
        observed_on: date,
        source: str,
    ) -> FxRate | None:
        return self._session.scalar(
            select(FxRate).where(
                FxRate.pair == pair,
                FxRate.rate_type == rate_type,
                FxRate.observed_on == observed_on,
                FxRate.source == source,
            )
        )
