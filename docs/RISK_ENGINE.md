# Risk engine — baseline v1 (`baseline-1.0.0`)

**Status:** Implemented for Stage 8 (deterministic + statistical layers). Causal interventions (Section 11) and FX/seasonality multipliers are **not** applied yet; seasonality multiplier `m = 1`. Language generation is out of scope.

This document is the engineering authority for numbers. The language model must never invent or alter these values.

## Layers

1. Deterministic inventory arithmetic (`days_of_cover`, shortfall).
2. Statistical estimation (demand, arrival-time distribution).
3. Causal reasoning — **deferred** (Stage 10).
4. Language generation — **deferred** (Stage 12).

## Constants (defaults)

| Symbol | Default | Meaning |
|---|---|---|
| `W` | 56 days | Lookback window over covered sales days |
| `H` | 14 days | EWMA half-life |
| `MIN_DEMAND_DAYS` | 14 | Below this → `insufficient_evidence`, no probability |
| `N_VENDOR_MIN` | 5 | Empirical lead/lateness when ≥ 5 delivered orders |
| `safety_days` | 3 | Suggested reorder quantity only (not in `P`) |
| Band edges | 0.25 / 0.50 / 0.80 | Workspace-configurable; **not calibrated truth** |

## 1. Sales series

For each calendar day `d` in `[as_of − W + 1, as_of]`:

- If `d` is **outside** `sales_coverage` → **exclude** (unknown; never treat as zero).
- If `d` is **inside** coverage and no `sales_daily` row → **zero**.
- If a row exists → use `quantity`.

## 2. Demand estimate

Let covered observations be `(x_i, age_i)` where `age_i = (as_of − day_i).days` and `x_i ≥ 0`.

Weight: `w_i = 2^(−age_i / H)`.

- If `n_covered ≥ 14`: exponentially weighted mean  
  `d̂ = Σ w_i x_i / Σ w_i`  
  Weighted variance: `σ̂² = Σ w_i (x_i − d̂)² / Σ w_i` (population form), `σ̂ = sqrt(σ̂²)`.
- If `1 ≤ n_covered < 14`: simple mean and sample std (ddof=1 if n>1 else 0); result status `insufficient_evidence` (no probability).
- If `n_covered = 0`: insufficient; no demand; no days-of-cover.

If ≥ 70% of covered days are zero → `demand_pattern = intermittent` (confidence penalty). Croston is **not** implemented.

`d̂_m = d̂ · m` with `m = 1` in Stage 8.

Zero demand with adequate coverage (`n_covered ≥ 14`, `d̂_m = 0`): `stockout_probability = 0`, band `low`, `days_of_cover = null`, flag `zero_demand_infinite_cover`.

## 3. Arrival time `A` (days from `as_of`)

Primary vendor only (backup never lowers risk).

**Open order** for the product (status `open`, outstanding qty > 0), earliest `expected_date`:

- `e = max(0, (expected_date − as_of).days)`
- If `n_vendor ≥ 5`: empirical lateness pmf over integer `δ = (actual − expected).days` from delivered orders; `A = e + δ`
- Else: `δ = 0` point mass; confidence capped at `medium`

**No open order:**

- If `n_vendor ≥ 5`: empirical lead-time pmf `L = (actual − order_date).days`
- Else: point mass at `typical_lead_time_days`

Missing primary vendor → `insufficient_evidence` (no probability).

## 4. Stock-out model probability

```
P(stockout) = Σ_a  w_a · P( D(a) ≥ S )
D(a) ~ Normal( μ = d̂_m · a ,  σ² = σ̂² · a )
```

`S` = on-hand stock. Open orders affect `A` only (not added to `S`).

- If `σ̂ = 0` or `a = 0` with `σ = 0`: `P = 1[μ ≥ S]` (for `a = 0`, μ = 0 so `P = 1[0 ≥ S]` i.e. 1 iff `S ≤ 0`).
- Else: `P(D ≥ S) = scipy.stats.norm.sf(S, loc=μ, scale=σ)` with `σ = σ̂·√a`.

**Interpretation:** this is a **model-based** estimate under independent daily demand and a normal approximation. It is **not** a calibrated real-world frequency. UI may show a percentage only when `confidence ≥ medium` (Section 10.5).

Derived:

- `days_of_cover = S / d̂_m` when `d̂_m > 0`, else `null`
- `expected_arrival_days = E[A] = Σ_a a·w_a`
- `expected_shortfall_days = max(0, E[A] − days_of_cover)` when days_of_cover is not null, else `null`

Risk bands (defaults): `low < 0.25 ≤ medium < 0.50 ≤ high < 0.80 ≤ critical`.

## 5. Confidence (0–100 → low / medium / high)

| Component | Points |
|---|---|
| Covered sales days ≥56 / 28–55 / 14–27 / <14 | 30 / 20 / 10 / 0 (+ insufficient if <14) |
| Not intermittent / intermittent | 15 / 0 |
| Vendor n≥10 / 5–9 / <5 | 25 / 15 / 0 (and **cap confidence at medium** if <5) |
| Coverage end within 7 / 8–21 / older days | 20 / 10 / 0 |
| Last stock adjustment within 14 days / older | 10 / 0 |

Map: `<40 → low`, `40–69 → medium`, `≥70 → high`. Stored in `data_quality`.

## 6. Persistence

`risk_snapshots` row per distinct `inputs_hash` (SHA-256 of canonical JSON inputs + `engine_version`). Same hash → reuse existing snapshot (no duplicate row).

## 7. Recalculation

- Explicit `POST …/risk/recalculate` runs assessment synchronously.
- Stock adjustments, sales commits, and order create/receipt/cancel enqueue `risk.recalculate_product` with dedupe key `{workspace_id}:risk:product:{product_id}`.
- Business mutations **must not** fail if enqueue fails (duplicate or error is logged / ignored).

## 8. Known limitations (Stage 8)

- No seasonality / FX / causal Shapley contributions.
- Normal demand approximation; intermittent demand not Croston.
- Vendor empirical distributions are unweighted frequencies.
- Alert lifecycle not opened here (Stage 11).
- Backtest harness not built in this stage.
