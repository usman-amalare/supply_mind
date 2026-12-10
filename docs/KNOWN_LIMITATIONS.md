# Known limitations

Honest gaps as of Stage 14 (security/ops hardening on Stages 11–13).

## Product / data

- Lunar dates for Eid/Ramadan in **2027–2028** are marked `needs_verification` (timeanddate tentative) until federal or Sultanate confirmation.
- National 2028 school-resumption placeholder is `needs_verification` with no cited federal calendar.
- Christmas/New Year commercial windows use ASSUMED bounds around verified holiday anchors.
- Seasonality uplift needs covered prior occurrences; otherwise `m=1` and tier `insufficient`.
- No default FX β; without owner-configured β or passing data/placebo tests, FX does not contribute.

## FX

- Default `FX_PROVIDER=manual`. Automatic updates require opt-in to `cbn_nfem`.
- CBN publishes business days only; weekends/holidays reuse the last observation and may look stale by wall clock until the next business day.
- Mid-market providers (e.g. ExchangeRate-API) were evaluated live but are not mixed into the official NFEM series.
- The brief’s “Naira rate updates without manual work” criterion remains unmet while the default provider is manual.

## Risk model

- Independent daily demand and normal approximation are assumptions, not calibrated frequencies.
- Intermittent demand is flagged, not modelled with Croston.
- Causal edges are documented domain assumptions; Shapley shares are not proven unique causes.
- `dowhy` / `pgmpy` are not used (D-026).
- Alert email delivery is implemented over SMTP but stays disabled until `SMTP_ENABLED=true` with host/from set. Recipients must be verified. Live Mailpit/production delivery is operator-verified, not CI-proven. SMTP does not claim exactly-once delivery (D-029).
- Live OpenAI explanations require configured key, model, prices, and caps; default is deterministic fallback (D-028). No live model id was verified in CI.
- `suggested_reorder_qty` is omitted from explanation requests until a verified formula exists.
- Monthly AI caps remain product-unresolved (D-008); null caps keep live AI disabled.
- OpenAI does not improve predictive accuracy; it only explains backend facts.
- Backtest harness is a later stage.
- Predictive accuracy claims require a measured backtest on stated data (Section 10.8); none claimed here.

## Platform

- Auth and explanation rate limits are in-process / single-process only; they do not share state across API replicas (D-030, D-034).
- Rate-limit keys use the socket peer IP; behind a reverse proxy that is usually the proxy. `X-Forwarded-For` is not trusted until a dedicated trusted-proxy design is deployed (D-034).
- `/health` and `/ready` do not prove worker liveness. Operators use `/ops/jobs`, worker logs, and job lock age (D-033).
- Sections 14–16 / Appendix A of the master prompt are missing (D-001).
- Frontend UI screens are not started (Stage 16). Stage 15 only freezes OpenAPI + TypeScript contracts.
- OpenAPI Decimal documentation prefers strings; some request parsers still accept JSON numbers for compatibility (D-037).
- Caddy / production edge TLS remain Stage 18.
