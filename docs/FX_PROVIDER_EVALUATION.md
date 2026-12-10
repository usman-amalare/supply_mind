# FX provider evaluation (Stage 9)

**Measured:** 2026-12-10. Live HTTP calls from the development machine. Do not treat documentation alone as proof.

## Candidates tested

### 1. Central Bank of Nigeria — NFEM rates (selected for auto-refresh)

| Field | Result |
|---|---|
| Provider | Central Bank of Nigeria |
| Endpoint | `https://www.cbn.gov.ng/api/GetAllNFEM_Rates` |
| Live call | HTTP 200, JSON array |
| Pair | USD/NGN (naira per US dollar) |
| Rate type | `official_nfem` — volume-weighted NFEM / official market rate (`weightedAvgRate`) |
| Latest observation (at test) | 2026-12-09, weightedAvgRate ≈ 1393.6736 |
| Update frequency | Business days (no weekend/holiday rows) |
| Historical | Yes — endpoint returns a multi-day series |
| Terms / auth | Public undocumented JSON feed; no API key observed |
| Rate limits | Not published; treat conservatively |
| Cost | Free public feed |
| Reliability | Responded successfully on 2026-12-10 |
| Adapter | `CbnNfemFxProvider` when `FX_PROVIDER=cbn_nfem` |

### 2. ExchangeRate-API open access (evaluated, not selected)

| Field | Result |
|---|---|
| Provider | ExchangeRate-API |
| Endpoint | `https://open.er-api.com/v6/latest/USD` |
| Live call | HTTP 200 |
| Pair | USD→NGN in `rates.NGN` (≈ 1374.60 on 2026-12-10) |
| Rate type | Mid-market reference (not Nigerian official/interbank) |
| Latest observation | `time_last_update_utc` 2026-12-10 |
| Update frequency | About once per day |
| Historical | Not via this open endpoint |
| Terms | Attribution required; caching allowed; no redistribution; rate limited |
| Cost | Free open tier |
| Decision | **Not selected** — different rate type from CBN NFEM; must not be mixed into the same series |

### 3. Frankfurter (spot check)

| Field | Result |
|---|---|
| `https://api.frankfurter.dev/v2/rate/usd/ngn` | HTTP 200; blended multi-provider rate (~1388.94) — not used |
| `https://api.frankfurter.dev/v2/providers/cbn/rates?base=USD&quotes=NGN` | HTTP 200; CBN-sourced (~1393.17 on 2026-12-09) — corroborates CBN |

## Product configuration

- Default `FX_PROVIDER=manual` (owner enters rates; auto-update not required).
- Optional `FX_PROVIDER=cbn_nfem` for automatic refresh every 6 hours (`fx.refresh` job).
- Staleness threshold 48 hours; last good observation retained on failure; stale FX is excluded from causal contributions.
- Workspace may set `fx_delay_beta` (assumption-based) and preferred `fx_rate_type`.
