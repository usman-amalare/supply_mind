"""Central Bank of Nigeria NFEM official/interbank USD/NGN adapter.

Live-verified 2026-12-10 against https://www.cbn.gov.ng/api/GetAllNFEM_Rates.
Rate type: official_nfem (volume-weighted NFEM / official market rate).
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation

import httpx

from supplymind.modules.signals.fx_types import FxObservation

CBN_NFEM_URL = "https://www.cbn.gov.ng/api/GetAllNFEM_Rates"
SOURCE_ID = "cbn_nfem"
RATE_TYPE = "official_nfem"
PAIR = "USD/NGN"

_MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}


class FxProviderError(Exception):
    """External FX response could not be validated."""


def parse_cbn_ratedate(value: str) -> date:
    # Example: "December-09-2026"
    parts = value.strip().split("-")
    if len(parts) != 3:
        raise FxProviderError(f"unrecognised CBN ratedate: {value!r}")
    month = _MONTHS.get(parts[0].casefold())
    if month is None:
        raise FxProviderError(f"unrecognised CBN month: {value!r}")
    try:
        day = int(parts[1])
        year = int(parts[2])
        return date(year, month, day)
    except ValueError as exc:
        raise FxProviderError(f"invalid CBN ratedate: {value!r}") from exc


def _parse_rate(raw: object) -> Decimal:
    try:
        rate = Decimal(str(raw))
    except (InvalidOperation, TypeError) as exc:
        raise FxProviderError("CBN rate is not numeric") from exc
    if rate <= 0:
        raise FxProviderError("CBN rate must be positive")
    return rate


class CbnNfemFxProvider:
    """Fetches the latest (or on_date) NFEM weighted-average USD/NGN rate."""

    def __init__(
        self,
        *,
        timeout_s: float = 20.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._timeout_s = timeout_s
        self._client = client

    @property
    def source_id(self) -> str:
        return SOURCE_ID

    @property
    def rate_type(self) -> str:
        return RATE_TYPE

    def get_rate(self, pair: str, on_date: date | None = None) -> FxObservation:
        if pair != PAIR:
            raise FxProviderError(f"unsupported pair: {pair}")
        fetched_at = datetime.now(tz=UTC)
        payload = self._fetch()
        if not isinstance(payload, list) or not payload:
            raise FxProviderError("CBN NFEM response is empty or not a list")
        rows: list[tuple[date, Decimal, object]] = []
        for item in payload:
            if not isinstance(item, dict):
                continue
            ratedate = item.get("ratedate")
            weighted = item.get("weightedAvgRate")
            if ratedate is None or weighted is None:
                continue
            rows.append((parse_cbn_ratedate(str(ratedate)), _parse_rate(weighted), item.get("id")))
        if not rows:
            raise FxProviderError("CBN NFEM response had no usable rows")
        rows.sort(key=lambda row: row[0], reverse=True)
        if on_date is None:
            observed_on, rate, raw_id = rows[0]
        else:
            eligible = [row for row in rows if row[0] <= on_date]
            if not eligible:
                raise FxProviderError(f"no CBN NFEM observation on or before {on_date.isoformat()}")
            observed_on, rate, raw_id = eligible[0]
        return FxObservation(
            pair=PAIR,
            rate=rate,
            rate_type=RATE_TYPE,
            observed_on=observed_on,
            source=SOURCE_ID,
            fetched_at=fetched_at,
            raw_ref=None if raw_id is None else f"cbn_nfem_id:{raw_id}",
        )

    def _fetch(self) -> object:
        headers = {"User-Agent": "SupplyMind/1.0 (+fx-evaluation)", "Accept": "application/json"}
        if self._client is not None:
            response = self._client.get(CBN_NFEM_URL, headers=headers, timeout=self._timeout_s)
        else:
            with httpx.Client(timeout=self._timeout_s, follow_redirects=True) as client:
                response = client.get(CBN_NFEM_URL, headers=headers)
        if response.status_code != 200:
            raise FxProviderError(f"CBN NFEM HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError as exc:
            raise FxProviderError("CBN NFEM response is not JSON") from exc
