# Explanation layer

**Status:** Implemented (Stage 12). Live OpenAI verification pending configuration (D-028).

## Roles

| Component | Role |
|---|---|
| Risk engine | Sole authority for probabilities, bands, demand, contributions, quantities |
| OpenAI API | Converts a backend-built fact payload into §12.4 prose |
| Deterministic fallback | Template text when OpenAI is unconfigured, capped, timed out, or invalid — **not** a local AI model |

OpenAI does **not** recalculate risk and does **not** improve predictive accuracy.

## Request (§12.2)

Built only from persisted `RiskSnapshot` + product (+ alert status flags). Respects `AI_SEND_PRODUCT_NAMES`. Omits `suggested_reorder_qty` until a formula is defined. Omits `stockout_chance_pct` when confidence is `low`.

## Response (§12.4)

`summary`, `factors[]`, `explanation`, `recommended_action`, `warnings` — strict Pydantic, `extra=forbid`, numeric audit, allowed actions only.

## Cache

`(workspace_id, snapshot_id, input_hash)` unique. Hash covers prompt/schema versions and material facts.

## Jobs

`explanation.generate` for live AI. Fallback paths do not enqueue.

## Configuration

Requires `explanations_configured()`: `OPENAI_API_KEY`, `OPENAI_MODEL`, both prices, both monthly caps. See `.env.example` and D-008 / D-028.
