# Risk engine — causal v1 (`causal-1.0.0`)

**Status:** Implemented for Stages 8–9 (deterministic + statistical + causal Shapley). Language generation is out of scope.

This document is the engineering authority for numbers. The language model must never invent or alter these values.

## Layers

1. Deterministic inventory arithmetic (`days_of_cover`, shortfall).
2. Statistical estimation (demand, arrival-time distribution).
3. Causal reasoning — DAG `causal-dag-v1` with exact Shapley over ≤ 3 treatable factors.
4. Language generation — **deferred** (Stage 12).

## Constants (defaults)

| Symbol | Default | Meaning |
|---|---|---|
| `W` | 56 days | Lookback window over covered sales days |
| `H` | 14 days | EWMA half-life |
| `MIN_DEMAND_DAYS` | 14 | Below this → `insufficient_evidence`, no probability |
| `N_VENDOR_MIN` | 5 | Empirical lead/lateness when ≥ 5 delivered orders **and** `vendor_reliability` enabled |
| `k` (seasonality shrink) | 2 | Shrink uplift toward 1 by `n/(n+k)` |
| `safety_days` | 3 | Suggested reorder quantity only (not in `P`) |
| Band edges | 0.25 / 0.50 / 0.80 | Workspace-configurable; **not calibrated truth** |
| FX staleness | 48 h | Stale FX excluded from contributions |
| FX refresh | 6 h | Job `fx.refresh` when `FX_PROVIDER=cbn_nfem` |

## 1. Sales series

For each calendar day `d` in `[as_of − W + 1, as_of]`:

- If `d` is **outside** `sales_coverage` → **exclude** (unknown; never treat as zero).
- If `d` is **inside** coverage and no `sales_daily` row → **zero**.
- If a row exists → use `quantity`.

Seasonality uplift may use a longer covered history (default 800 days) for prior event occurrences only.

## 2. Demand estimate

Let covered observations be `(x_i, age_i)` where `age_i = (as_of − day_i).days` and `x_i ≥ 0`.

Weight: `w_i = 2^(−age_i / H)`.

- If `n_covered ≥ 14`: exponentially weighted mean  
  `d̂ = Σ w_i x_i / Σ w_i`  
  Weighted variance: `σ̂² = Σ w_i (x_i − d̂)² / Σ w_i` (population form), `σ̂ = sqrt(σ̂²)`.
- If `1 ≤ n_covered < 14`: simple mean and sample std (ddof=1 if n>1 else 0); result status `insufficient_evidence` (no probability).
- If `n_covered = 0`: insufficient; no demand; no days-of-cover.

If ≥ 70% of covered days are zero → `demand_pattern = intermittent` (confidence penalty). Croston is **not** implemented.

`d̂_m = d̂ · m` where `m` is the seasonality multiplier from Section 11 (1 when seasonality is disabled, insufficient, or not applicable).

Zero demand with adequate coverage (`n_covered ≥ 14`, `d̂_m = 0`): `stockout_probability = 0`, band `low`, `days_of_cover = null`, flag `zero_demand_infinite_cover`.

## 3. Arrival time `A` (days from `as_of`)

Primary vendor only (backup never lowers risk).

Treatable factor `vendor_reliability` (when **enabled** and `n_vendor ≥ 5`):

- Open order: `A = e + δ` with empirical lateness pmf.
- No open order: empirical lead-time pmf.

When `vendor_reliability` is **disabled** or insufficient (`n_vendor < 5`):

- Open order: `δ = 0` (on-time at expected date).
- No open order: point mass at `typical_lead_time_days`.

FX factor (when enabled, quantifiable, vendor `imports_goods`, FX fresh): shift `A` by `δ_fx = β · max(0, Δ30)` days (integer rounded).

Missing primary vendor → `insufficient_evidence` (no probability).

## 4. Stock-out model probability

```
P(stockout) = Σ_a  w_a · P( D(a) ≥ S )
D(a) ~ Normal( μ = d̂_m · a ,  σ² = σ̂² · a )
```

`S` = on-hand stock. Open orders affect `A` only (not added to `S`).

- If `σ̂ = 0` or `a = 0` with `σ = 0`: `P = 1[μ ≥ S]`.
- Else: `P(D ≥ S) = scipy.stats.norm.sf(S, loc=μ, scale=σ)` with `σ = σ̂·√a`.

**Interpretation:** model-based estimate under independent daily demand and a normal approximation. **Not** a calibrated real-world frequency. UI may show a percentage only when `confidence ≥ medium` (Section 10.5).

Derived:

- `days_of_cover = S / d̂_m` when `d̂_m > 0`, else `null`
- `expected_arrival_days = E[A]`
- `expected_shortfall_days = max(0, E[A] − days_of_cover)` when days_of_cover is not null

Risk bands (defaults): `low < 0.25 ≤ medium < 0.50 ≤ high < 0.80 ≤ critical`.

## 5. Causal DAG (`causal-dag-v1`)

```
SeasonalEvent ──► DemandMultiplier (m) ──► DemandRate ──► StockDepletion ──► StockOut
VendorReliability ──► ArrivalDelay (δ) ──► ArrivalTime (A) ──► StockOut
FxDepreciation ──► ArrivalDelay (δ_fx)     [only imports_goods vendors]
StockOnHand ──► StockDepletion
```

Treatable factors: `seasonality`, `vendor_reliability`, `fx_rate`. Baseline stock vs demand vs nominal lead is reported as `stock_position` = `risk(∅)`.

### Seasonality → `m`

Calendar (`nigeria_seasonal_events_v1.json`) identifies overlapping events. **Never** supplies hand-picked multipliers.

For each verified overlapping event, uplift = mean daily sales during prior occurrence(s) ÷ mean daily sales in the equal-length pre-event baseline, shrunk toward 1 by `n/(n+k)` (`k=2`). Product of per-event multipliers. No covered prior occurrence → that event contributes `m=1`, tier `insufficient` ("event upcoming, uplift unknown").

### Vendor reliability → `δ`

Empirical lateness when `n_vendor ≥ 5` and factor enabled (`data_estimated`). Else `insufficient` / disabled → on-time.

### FX → `δ_fx`

`Δ30` = fraction change in NGN-per-USD over ~30 days within a **single** `rate_type`. Positive means NGN depreciation. Applies only if `imports_goods`.

`β` is `data_estimated` only with ≥ 15 import deliveries, OLS of lateness on lagged `Δ30`, and shuffled-FX placebo refutation (`|slope| > |placebo|`). Otherwise `assumption_based` only if the owner set `fx_delay_beta`. No invented default β. Stale FX → exclude.

### Exact Shapley

For each subset `T` of enabled **quantifiable** factors, `risk(T)` uses actual values for factors in `T` and neutrals otherwise (`m=1`, `δ=0`, `δ_fx=0`). Contribution = Shapley value. Identity: `risk(∅) + Σ φ_i = risk(all)`. Shares shown only when `risk(all) ≥ 0.05`. Stale/insufficient factors are excluded with reasons.

Disabling a factor changes the computation.

## 6. Confidence (0–100 → low / medium / high)

| Component | Points |
|---|---|
| Covered sales days ≥56 / 28–55 / 14–27 / <14 | 30 / 20 / 10 / 0 (+ insufficient if <14) |
| Not intermittent / intermittent | 15 / 0 |
| Vendor n≥10 / 5–9 / <5 | 25 / 15 / 0 (and **cap confidence at medium** if <5) |
| Coverage end within 7 / 8–21 / older days | 20 / 10 / 0 |
| Last stock adjustment within 14 days / older | 10 / 0 |

Map: `<40 → low`, `40–69 → medium`, `≥70 → high`. Stored in `data_quality`.

## 7. Persistence

`risk_snapshots` row per distinct `inputs_hash` (SHA-256 of canonical JSON inputs + `engine_version`). Same hash → reuse existing snapshot. Evidence stores DAG version, factor tiers, parameters, and arrival meta. Contributions store Shapley outputs.

## 8. Recalculation

- Explicit `POST …/risk/recalculate` runs assessment synchronously.
- Stock adjustments, sales commits, and order create/receipt/cancel enqueue `risk.recalculate_product` with dedupe key `{workspace_id}:risk:product:{product_id}`.
- `fx.refresh` refreshes the configured provider (no-op fetch when `manual`).

## 9. What this does **not** establish

- Edges are **documented domain assumptions**, not proven causal effects from an RCT.
- Shapley shares are intervention attributions under this DAG, not unique true causes.
- `dowhy` / `pgmpy` are not dependencies (D-026): exact Shapley for n≤3 and a hand placebo suffice; no measured gain justified adding them.
- Synthetic or unit-test data is not evidence of real-world predictive accuracy.

## 10. Alert synchronization (Stage 11)

After a successful recalculation (new snapshot **or** reused `inputs_hash`), `RiskService` runs `AlertService.sync_from_snapshot` in the same transaction:

- `stockout_risk` opens when band is `medium` / `high` / `critical` and probability is non-null.
- `reorder_point_reached` opens when evidence flag is true (independent of stock-out band).
- Severity increases update the open alert and record escalation notifications (`escalated:{from}:{to}`).
- Stock-out auto-resolve uses hysteresis against the **triggering** band's lower edge (default −0.05). Reorder alerts clear when the flag is false (no probability hysteresis).
- Insufficient-evidence / null probability does not open stock-out alerts.

Risk formulas are unchanged. Alert failures roll back with the recalculation transaction.

## 11. Known limitations

- Normal demand approximation; intermittent demand not Croston.
- Vendor empirical distributions are unweighted frequencies.
- Email delivery for alert notifications is deferred to Stage 13 (`pending_delivery` only).
- Backtest harness not built.
- Lunar dates for 2027–2028 and the national 2028 school placeholder remain `needs_verification` until cited confirmation.
- Automatic FX requires `FX_PROVIDER=cbn_nfem`; default remains manual.
