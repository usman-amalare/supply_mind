"""FX refresh, manual entry, and staleness handling."""

from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from supplymind.clock import Clock
from supplymind.config import Settings
from supplymind.core.errors import AppError
from supplymind.modules.audit.repository import AuditRepository
from supplymind.modules.signals.fx_cbn import CbnNfemFxProvider, FxProviderError
from supplymind.modules.signals.fx_depreciation import is_stale
from supplymind.modules.signals.fx_repository import FxRepository
from supplymind.modules.signals.fx_types import FxObservation
from supplymind.modules.signals.models import FxRate

_logger = logging.getLogger("supplymind.fx")

MANUAL_SOURCE = "manual"
DEFAULT_RATE_TYPE = "official_nfem"


class FxService:
    def __init__(
        self,
        session: Session,
        *,
        clock: Clock,
        settings: Settings,
        actor_id: UUID | None = None,
        workspace_id: UUID | None = None,
        request_id: str | None = None,
    ) -> None:
        self._session = session
        self._repo = FxRepository(session)
        self._clock = clock
        self._settings = settings
        self._actor_id = actor_id
        self._workspace_id = workspace_id
        self._request_id = request_id
        self._audit = AuditRepository(session)

    def latest_status(self, *, rate_type: str | None = None) -> dict[str, object]:
        preferred = rate_type or self._preferred_rate_type()
        row = self._repo.latest(rate_type=preferred)
        if row is None:
            row = self._repo.latest()
        if row is None:
            return {
                "pair": "USD/NGN",
                "available": False,
                "stale": True,
                "provider": self._settings.fx_provider,
                "rate_type": preferred,
                "message": "no_fx_observation",
            }
        stale = is_stale(
            row,
            now=self._clock.now(),
            staleness_hours=self._settings.fx_staleness_hours,
        )
        return {
            "pair": row.pair,
            "available": True,
            "stale": stale,
            "provider": self._settings.fx_provider,
            "rate": format(row.rate, "f"),
            "rate_type": row.rate_type,
            "observed_on": row.observed_on.isoformat(),
            "source": row.source,
            "fetched_at": row.fetched_at.isoformat(),
        }

    def refresh(self) -> dict[str, object]:
        """Fetch from configured provider; keep last good value on failure."""
        provider_name = self._settings.fx_provider
        if provider_name == "manual":
            latest = self._repo.latest()
            # Read-only for manual provider — no durable mutation, no audit event.
            return {
                "refreshed": False,
                "provider": "manual",
                "kept_last_good": latest is not None,
                "message": "manual_provider_no_auto_fetch",
                "latest": self.latest_status(),
            }
        if provider_name == "cbn_nfem":
            try:
                observation = CbnNfemFxProvider().get_rate("USD/NGN")
            except FxProviderError as exc:
                _logger.warning("fx_refresh_failed", extra={"error": str(exc)})
                self._audit_refresh(
                    outcome="failed",
                    provider=provider_name,
                    after={
                        "message": "refresh_failed",
                        "kept_last_good": self._repo.latest() is not None,
                    },
                )
                return {
                    "refreshed": False,
                    "provider": provider_name,
                    "kept_last_good": self._repo.latest() is not None,
                    "message": f"refresh_failed:{exc}",
                    "latest": self.latest_status(),
                }
            before = self._observation_audit(
                self._repo.get_by_observation(
                    pair=observation.pair,
                    rate_type=observation.rate_type,
                    observed_on=observation.observed_on,
                    source=observation.source,
                )
            )
            stored = self._store(observation)
            after = self._observation_audit(
                self._repo.get_by_observation(
                    pair=observation.pair,
                    rate_type=observation.rate_type,
                    observed_on=observation.observed_on,
                    source=observation.source,
                )
            )
            self._audit_refresh(
                outcome="succeeded",
                provider=provider_name,
                before=before,
                after={
                    **(after or {}),
                    "created": stored,
                },
            )
            return {
                "refreshed": True,
                "provider": provider_name,
                "created": stored,
                "latest": self.latest_status(rate_type=observation.rate_type),
            }
        raise AppError("invalid_config", f"Unknown FX_PROVIDER={provider_name}", status_code=500)

    def manual_enter(
        self,
        *,
        rate: Decimal,
        observed_on: date,
        rate_type: str,
        note: str | None = None,
    ) -> FxRate:
        if rate <= 0:
            raise AppError("validation_error", "rate must be positive", status_code=422)
        if not rate_type.strip():
            raise AppError("validation_error", "rate_type is required", status_code=422)
        observation = FxObservation(
            pair="USD/NGN",
            rate=rate,
            rate_type=rate_type.strip(),
            observed_on=observed_on,
            source=MANUAL_SOURCE,
            fetched_at=self._clock.now(),
            raw_ref=None if note is None else note[:500],
        )
        existing = self._repo.get_by_observation(
            pair=observation.pair,
            rate_type=observation.rate_type,
            observed_on=observation.observed_on,
            source=observation.source,
        )
        before = self._observation_audit(existing)
        if existing is not None:
            existing.rate = observation.rate
            existing.fetched_at = observation.fetched_at
            existing.raw_ref = observation.raw_ref
            self._audit_manual(
                before=before, after=self._observation_audit(existing), created=False
            )
            self._session.commit()
            return existing
        row = self._repo.add_observation(observation)
        try:
            self._session.flush()
            self._audit_manual(before=before, after=self._observation_audit(row), created=True)
            self._session.commit()
        except IntegrityError:
            self._session.rollback()
            existing = self._repo.get_by_observation(
                pair=observation.pair,
                rate_type=observation.rate_type,
                observed_on=observation.observed_on,
                source=observation.source,
            )
            if existing is None:
                raise
            return existing
        return row

    def _store(self, observation: FxObservation) -> bool:
        existing = self._repo.get_by_observation(
            pair=observation.pair,
            rate_type=observation.rate_type,
            observed_on=observation.observed_on,
            source=observation.source,
        )
        if existing is not None:
            existing.rate = observation.rate
            existing.fetched_at = observation.fetched_at
            existing.raw_ref = observation.raw_ref
            self._session.commit()
            return False
        self._repo.add_observation(observation)
        try:
            self._session.commit()
            return True
        except IntegrityError:
            self._session.rollback()
            return False

    def _preferred_rate_type(self) -> str:
        if self._settings.fx_provider == "cbn_nfem":
            return DEFAULT_RATE_TYPE
        return DEFAULT_RATE_TYPE

    def _actor(self) -> str:
        if self._actor_id is not None:
            return str(self._actor_id)
        return "system:fx"

    def _observation_audit(self, row: FxRate | None) -> dict[str, object] | None:
        if row is None:
            return None
        return {
            "pair": row.pair,
            "rate": format(row.rate, "f"),
            "rate_type": row.rate_type,
            "observed_on": row.observed_on.isoformat(),
            "source": row.source,
            # raw_ref may contain operator notes; omit to avoid unexpected free text.
        }

    def _audit_manual(
        self,
        *,
        before: dict[str, object] | None,
        after: dict[str, object] | None,
        created: bool,
    ) -> None:
        self._audit.append(
            workspace_id=self._workspace_id,
            actor=self._actor(),
            action="fx_manual_created" if created else "fx_manual_updated",
            entity_type="fx_rate",
            entity_id=None,
            before=before,
            after=after,
            request_id=self._request_id,
        )

    def _audit_refresh(
        self,
        *,
        outcome: str,
        provider: str,
        before: dict[str, object] | None = None,
        after: dict[str, object] | None = None,
    ) -> None:
        action = "fx_refresh_failed" if outcome == "failed" else "fx_refresh_succeeded"
        payload_after: dict[str, object] = {"provider": provider, "outcome": outcome}
        if after:
            payload_after.update(after)
        self._audit.append(
            workspace_id=self._workspace_id,
            actor=self._actor(),
            action=action,
            entity_type="fx_rate",
            entity_id=None,
            before=before,
            after=payload_after,
            request_id=self._request_id,
        )
