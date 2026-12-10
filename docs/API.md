# API

Backend routes through Stage 14 (auditability / ops monitoring), with the Stage 15 OpenAPI contract freeze. Business paths are under `/api/v1`. JSON only unless noted (CSV upload is multipart). Operator job summary is outside `/api/v1` (see below).

Errors use `{ "error": { "code", "message", "details"?, "request_id" } }`. `details` is omitted when there is nothing useful to add. Responses do not include stack traces, SQL, password hashes, or session tokens.

`/docs` and `/openapi.json` are available outside production and disabled when `APP_ENV=production`. The committed contract artifact is `docs/openapi.json` (regenerate with `scripts/export_openapi.py`). TypeScript types are generated to `frontend/src/api/schema.d.ts` via `openapi-typescript` (D-035–D-039).

## Data conventions (Stage 15)

- **Decimals (quantities and money):** JSON responses encode `Decimal` fields as **strings** (exact fixed-point). OpenAPI documents them as `string`. Clients should prefer sending decimal strings in requests; the backend still accepts numeric JSON for many request fields via Pydantic.
- **Dates:** calendar `date` → `YYYY-MM-DD`. Timestamps → ISO-8601 `date-time` with timezone.
- **UUIDs:** string `uuid` format.
- **Pagination:** `{items, page, page_size, total}` with `page_size` ≤ 100.
- **Nullability:** optional response fields use `null` when absent; OpenAPI uses `anyOf` with `null` where applicable.
- **Tenancy:** workspace id is never accepted from the client as authority. It comes from the session membership.

## Session cookie

Name: `SESSION_COOKIE_NAME` (default `supplymind_session`).

- `HttpOnly`
- `SameSite` from `SESSION_COOKIE_SAMESITE` (default `lax`)
- `Secure` when `SESSION_COOKIE_SECURE` is true. Production refuses to start otherwise.
- `Path=/`
- No `Domain`
- `Max-Age` is the absolute timeout in seconds

The raw session token is not in JSON, logs, or the URL. The database stores SHA-256 hashes of the session token and the CSRF token.

Absolute lifetime is `SESSION_ABSOLUTE_TIMEOUT_HOURS` (default 12) from creation. It does not move when the session is used. Idle lifetime is `SESSION_IDLE_TIMEOUT_HOURS` (default 1) since `last_seen_at`. Both use the application clock.

Login revokes the session cookie presented with that login and sets a new cookie. Other devices remain signed in until revoke-all.

## CSRF

Header: `CSRF_HEADER_NAME` (default `X-CSRF-Token`).

Registration and login return `csrf_token` once. `GET /api/v1/auth/csrf` rotates it; the previous value stops working. Unsafe methods on cookie-authenticated routes require the header. The session cookie is not accepted in place of the header.

Unauthenticated exceptions, because they have no session-bound token yet:

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/password-resets`
- `POST /api/v1/auth/password-resets/confirm`

## CORS

`FRONTEND_ORIGINS` is a comma-separated allowlist. A wildcard is rejected. Credentialed requests are allowed only for listed origins. Production requires `https://` origins.

## Rate limits

Signup, login, and password reset are limited in-process per socket address. Defaults: `AUTH_RATE_LIMIT_ATTEMPTS=20` per `AUTH_RATE_LIMIT_WINDOW_SECONDS=600`, in separate buckets. Explanation generate POSTs use `EXPLANATION_RATE_LIMIT_ATTEMPTS=30` / `EXPLANATION_RATE_LIMIT_WINDOW_SECONDS=600`, keyed by authenticated user and socket IP. A second API process would not share counters. `429` uses code `rate_limited` and includes `Retry-After`.

## Auth

### `POST /api/v1/auth/register`

Body: `email`, `password` (10–128 characters), `workspace_name`. Unknown fields, including `workspace_id`, are rejected.

`201` returns `user` (`id`, `email`), `workspace` (id, name, industry, size_band, timezone, currency, onboarding_step, onboarding_completed_at), and `csrf_token`. Sets the session cookie.

The email is trimmed and lowercased. The workspace is created with timezone `Africa/Lagos`, currency `NGN`, and onboarding step `company`, plus an owner membership and a settings row. Password hashes are Argon2id.

`409` `registration_conflict` when the email is already registered, including a different case. `422` when the body is invalid. Neither response contains the password or a hash.

### `POST /api/v1/auth/login`

Body: `email`, `password`. `200` has the same shape as registration and sets a new cookie.

`401` `invalid_credentials` with the message `Email or password is incorrect.` for an unknown email, a wrong password, an inactive user, a malformed stored hash, and a user without exactly one owner membership.

### `POST /api/v1/auth/logout`

Requires the session cookie and CSRF header. Revokes that session, then clears the cookie. `204` only after the revoke is committed.

### `POST /api/v1/auth/sessions/revoke`

Requires the session cookie and CSRF header. Revokes every active session for the user, then clears the cookie. `204` only after the update is committed. Previously issued cookies then fail.

### `GET /api/v1/auth/me`

Requires the session cookie. Returns `id` and `email`.

### `GET /api/v1/auth/csrf`

Requires the session cookie. Returns a new `csrf_token` and invalidates the previous one.

### `POST /api/v1/auth/password-resets`

Body: `email`. Always `204` with an empty body, whether or not the email exists. A hashed single-use token is stored for `PASSWORD_RESET_TTL_MINUTES` (default 30) when the account is active. The token is never returned. When SMTP is enabled and configured, the reset email is sent (Stage 13).

### `POST /api/v1/auth/password-resets/confirm`

Body: `token`, `password`. `204` on success: the password is replaced, the token is spent, and every session for that user is revoked. Unknown, expired, and already-used tokens return `400` `reset_rejected` with the same message.

## Workspace

The workspace is the one owned by the session. These routes do not take a workspace id.

### `GET /api/v1/workspace`

Returns the session workspace (`id`, `name`, `industry`, `size_band`, `timezone`, `currency`, `onboarding_step`, `onboarding_completed_at`). A `workspace_id` query parameter is ignored.

### `PATCH /api/v1/workspace`

Body: any non-empty subset of `name`, `industry`, `size_band`. Requires CSRF. Extra fields are rejected. Omitting a field leaves it unchanged; explicit `null` clears `industry` or `size_band`. `name` cannot be null. Currency and timezone are not editable on this route.

### `GET /api/v1/workspace/settings`

Returns `notification_prefs` (`recipient_emails`, `cooldown_hours`), `enabled_risk_factors` (`vendor_reliability`, `fx_rate`, `seasonality`), `fx_delay_beta` (nullable owner assumption), and `fx_rate_type` (nullable preferred observation type). Alert thresholds and AI caps remain out of this response. Adding recipient emails creates unverified `notification_recipients` rows; alert SMTP requires verification (below).

### `PATCH /api/v1/workspace/settings`

Body: any non-empty subset of `notification_prefs`, `enabled_risk_factors`, `fx_delay_beta`, and `fx_rate_type`. Requires CSRF. Present fields replace those values; omitted fields are unchanged. Risk-factor lists are deduped and stored in canonical order. Setting `fx_delay_beta` is an explicit owner assumption (no invented default). Replacing `recipient_emails` drops verification for removed addresses.

### `POST /api/v1/workspace/notification-recipients/verification-requests`

Body: `{ "email" }`. CSRF. Sends a verification message when SMTP is configured. Address must already be in notification prefs. `204`.

### `POST /api/v1/workspace/notification-recipients/verifications`

Body: `{ "email", "token" }`. CSRF. Confirms the token for the current workspace only. `204` or `400`.

Missing settings for the caller's own workspace return `404` `not_found`. Another workspace's settings are not addressable on these routes.

A session whose user has no membership, or more than one, receives `403` `workspace_unavailable`.

## Onboarding

Guided progression for the owner workspace (D-020). Order: `company` → `vendors` → `products` → `sales_history` → `risk_factors` → `finish`.

### `GET /api/v1/onboarding`

Authenticated. Returns `step`, `completed_at`, `next_step`, `can_advance`, `blocking_reasons`, and `checklist` (`company_profile_complete`, `active_vendor_count`, `active_product_with_primary_count`, `enabled_risk_factors`). Query `workspace_id` is ignored.

### `POST /api/v1/onboarding/advance`

Authenticated + CSRF. Advances exactly one step when the current step's gates pass. Company requires industry and size_band. Vendors require ≥1 active vendor. Products require ≥1 active product with a primary vendor. Sales history is optional and always advanceable. Risk factors may be empty. Advancing into `finish` sets `onboarding_completed_at`.

Errors: `409` `onboarding_incomplete` (with `blocking_reasons`) or `onboarding_completed`.

## Catalog

All catalog routes require the session cookie. Mutations require the CSRF header. Every query and write is scoped to the session workspace. A client `workspace_id` is rejected on write bodies (`extra=forbid`) and is not used as a filter. Another workspace's id returns `404` `not_found`.

List responses use `{items, page, page_size, total}`. Default `page=1`, `page_size=20`, maximum `page_size=100`. Ordering is by name then id for vendors, and by sku then id for products. Optional `q` searches name/contact (vendors) or sku/name (products). Optional `include_archived=true` includes soft-archived rows; the default is active rows only. `GET` by id still returns an archived row in the caller's workspace.

### Vendors

#### `POST /api/v1/vendors`

Body: `name`, optional `contact_name`, `contact_email`, `contact_phone`, `typical_lead_time_days` (0–3650), `imports_goods` (default false). `201` returns the vendor view.

#### `GET /api/v1/vendors`

Paginated list. Query: `page`, `page_size`, `include_archived`, `q`.

#### `GET /api/v1/vendors/{vendor_id}`

Returns one vendor, including when archived.

#### `PATCH /api/v1/vendors/{vendor_id}`

Updates allowed fields on an active vendor. Archived vendors return `404`.

#### `POST /api/v1/vendors/{vendor_id}/archive`

Sets `archived_at`. Idempotent if already archived. `409` `vendor_in_use` when the vendor is still primary or backup for any active product. Relationships are not deleted. There is no restore endpoint in this stage.

### Products

#### `POST /api/v1/products`

Body: `sku`, `name`, `unit`, `reorder_threshold` (≥ 0), optional `current_stock` (default 0), optional `unit_cost` with `unit_cost_currency` (both required together). `201` returns the product. `409` `sku_conflict` when `lower(sku)` already exists in the workspace, including for archived products.

`current_stock` may be set only on create. Create always writes one `stock_adjustments` row with reason `initial` in the same transaction: `delta` and `balance_after` equal the opening quantity (including explicit or default zero). A failed ledger insert rolls back the product.

#### `GET /api/v1/products`

Paginated list. Query: `page`, `page_size`, `include_archived`, `q`.

#### `GET /api/v1/products/{product_id}`

Returns one product, including when archived.

#### `PATCH /api/v1/products/{product_id}`

Updates `sku`, `name`, `unit`, `reorder_threshold`, and unit cost fields on an active product. `current_stock` is rejected. `clear_unit_cost: true` clears both cost fields. `409` `sku_conflict` on a case-insensitive clash.

#### `POST /api/v1/products/{product_id}/archive`

Sets `archived_at`. Idempotent if already archived. Product–vendor links remain. There is no restore endpoint in this stage.

### Product vendors

Roles are path values `primary` or `backup`. At most one of each per product. The same vendor cannot hold both roles.

#### `GET /api/v1/products/{product_id}/vendors`

Returns the product's links with `vendor_name` and `vendor_archived_at`.

#### `PUT /api/v1/products/{product_id}/vendors/{role}`

Body: `vendor_id`. Assigns or replaces that role. Replacing primary removes the previous primary first. The same vendor already in that role is a no-op success. `409` `vendor_role_conflict` when that vendor already holds the other role. `409` `product_vendor_conflict` when a uniqueness constraint fails (including concurrent primary assignment). The vendor and product must be active and in the session workspace.

#### `DELETE /api/v1/products/{product_id}/vendors/{role}`

Removes that role. `204`. Missing role returns `404`.

### Stock ledger

Quantities use `NUMERIC(14,3)`. Actor, workspace, and `balance_after` are server-derived. There is no update or delete endpoint for ledger rows. Corrections are new rows with reason `correction`.

Allowed public adjustment reasons: `receipt`, `sale_deduction`, `damage`, `correction`, `manual_count`. Reason `initial` is reserved for product create and the Stage 4 baseline backfill.

Sign rules: `receipt` requires a positive delta; `sale_deduction` and `damage` require a negative delta; `correction` and `manual_count` accept either sign. Zero deltas are rejected. An adjustment that would leave `current_stock` below zero returns `409` `insufficient_stock`. Archived products return `404` (same non-disclosing shape as a missing product).

`source_ref` is optional free text (max 200). This endpoint does not treat it as an idempotency key. Duplicate `initial` rows are blocked by a partial unique index.

#### `POST /api/v1/products/{product_id}/stock-adjustments`

Authenticated + CSRF. Body: `delta`, `reason`, optional `note` (max 2000), optional `source_ref`. `201` returns the committed adjustment (`id`, `product_id`, `delta`, `reason`, `note`, `actor_user_id`, `balance_after`, `source_ref`, `created_at`). Locks the product row, updates `products.current_stock`, appends one ledger row, and writes audit action `stock_adjusted` in one transaction.

Errors: `404` `not_found`; `409` `insufficient_stock` / `ledger_uninitialized` / `ledger_conflict`; `422` `validation_error` / `invalid_adjustment`.

#### `GET /api/v1/products/{product_id}/stock-adjustments`

Authenticated. Paginated newest-first (`created_at` desc, `id` desc). Query: `page`, `page_size` (max 100), optional `reason`. Envelope `{items, page, page_size, total}`.

#### `GET /api/v1/products/{product_id}/stock`

Authenticated. Returns `{product_id, current_stock, ledger_status, latest_balance_after}`. `ledger_status` is `ok` when the latest ledger `balance_after` matches `current_stock`, `uninitialized` when there are no ledger rows, or `mismatch` when they disagree. This endpoint never rewrites stock or the ledger.

## Sales history import

CSV sales history feeds demand estimation. It does not change on-hand stock unless `deduct_from_stock=true` on upload (default false). See D-021.

Supported UTF-8 CSV columns (headers required, case-insensitive): `sku`, `sale_date`, `quantity`. `date_format` is `iso` (`YYYY-MM-DD`) only. Limits: `CSV_MAX_BYTES` / `CSV_MAX_ROWS`.

### `POST /api/v1/sales-imports`

Authenticated + CSRF. Rate-limited. Multipart form: `file` (`.csv`), optional `date_format` (default `iso`), `duplicate_policy` (`skip` \| `replace` \| `reject`, default `skip`), `deduct_from_stock` (default false).

Parses synchronously into staged rows. `201` returns import summary. Status is `previewed` when the file structure is usable, otherwise `failed`. Same `file_sha256` in the workspace → `409` `duplicate_import_file`. Oversized file → `413` `payload_too_large`.

### `GET /api/v1/sales-imports`

Authenticated. Paginated import history, newest first.

### `GET /api/v1/sales-imports/{import_id}`

Authenticated. One import summary. Foreign ids → `404`.

### `GET /api/v1/sales-imports/{import_id}/rows`

Authenticated. Paginated staged rows. Optional `status` filter.

### `POST /api/v1/sales-imports/{import_id}/commit`

Authenticated + CSRF. Commits valid rows into `sales_daily`, expands `sales_coverage`, optionally writes `sale_deduction` ledger entries. On `replace` + `deduct_from_stock`, appends a compensating `correction` for a prior deducted quantity before the new deduction (D-021). Idempotent if already `committed`. Non-previewed imports → `409` `import_not_committable`. Policy `reject` on existing product/date → `409` `sales_duplicate`. Insufficient stock when deducting rolls back the commit.

### `GET /api/v1/products/{product_id}/sales-daily`

Authenticated. Paginated daily sales for a product. Optional `date_from`, `date_to`.

### `GET /api/v1/products/{product_id}/sales-coverage`

Authenticated. Returns `{product_id, covered_from, covered_to}`. Missing coverage → `404` `coverage_missing`.

## Orders and delivery performance

Records vendor orders and receipts so delivery performance can be measured. Not procurement automation. See D-023.

### `POST /api/v1/orders`

Authenticated + CSRF. Body: `vendor_id`, `order_date`, `expected_date`, `lines` (`product_id`, `qty_ordered` > 0). Vendor and products must be active in the workspace. Duplicate product on one order → `422`. `expected_date` before `order_date` → `422`. Creates status `open`. `201` returns `OrderView` (includes `qty_outstanding`, `is_late`).

### `GET /api/v1/orders`

Authenticated. Paginated. Optional filters: `vendor_id`, `status` (`open` \| `delivered` \| `cancelled`). Unknown `vendor_id` → `404`.

### `GET /api/v1/orders/{order_id}`

Authenticated. One order with lines. Foreign ids → `404`.

### `POST /api/v1/orders/{order_id}/receipts`

Authenticated + CSRF. Body: `lines` (`product_id`, `qty` > 0), optional `actual_delivery_date`, optional `complete` (default false). Applies each qty to outstanding, appends `receipt` stock ledger rows, audits in one transaction. Over-receipt → `409` `receipt_exceeds_ordered`. Non-open → `409` `order_not_open`. When all lines are fully received, or `complete=true` with nothing outstanding, status becomes `delivered` and `actual_delivery_date` is set (request value or today). `complete=true` with outstanding qty → `409` `order_incomplete`. `actual_delivery_date` without completing → `422`.

### `POST /api/v1/orders/{order_id}/cancel`

Authenticated + CSRF. Cancels an `open` order with no receipts. Otherwise `409` (`order_not_open` or `order_has_receipts`).

### `GET /api/v1/vendors/{vendor_id}/delivery-performance`

Authenticated. Returns delivered-order observations and aggregates for one vendor. `evidence_status` is `insufficient` when fewer than 5 delivered orders, else `sufficient`. `on_time_rate` / means are null only when there are zero deliveries. Foreign vendor → `404`.

## Risk assessments

Causal stock-out assessments (`causal-1.0.0`). Formulas in `docs/RISK_ENGINE.md` / D-025 / D-026. `stockout_probability` may be null when evidence is insufficient. Contributions use exact Shapley when factors are enabled and quantifiable. Numbers come only from the risk engine.

### `GET /api/v1/risk-snapshots`

Authenticated. Paginated latest snapshot per product in the workspace.

### `GET /api/v1/products/{product_id}/risk`

Authenticated. Latest snapshot for one product. Missing snapshot or foreign id → `404`.

### `GET /api/v1/products/{product_id}/risk/history`

Authenticated. Paginated historical snapshots for one product, newest first. Unknown product → `404`.

### `POST /api/v1/products/{product_id}/risk/recalculate`

Authenticated + CSRF. Runs assessment synchronously. Same `inputs_hash` reuses the existing snapshot (`reused_existing: true`). Response: `{snapshot, reused_existing}`. Alert synchronization runs after a new snapshot and also when an existing snapshot is reused.

Stock adjustments, sales commits, and order create/receipt/cancel also enqueue `risk.recalculate_product` (deduped). Enqueue failure does not fail those mutations.

## Alerts

Workspace-scoped alert lifecycle (Stage 11). Types: `stockout_risk`, `reorder_point_reached`. Statuses: `open`, `acknowledged`, `resolved`, `auto_resolved`. Numbers still come only from risk snapshots; alerts mirror lifecycle state.

### `GET /api/v1/alerts`

Authenticated. Paginated list (`page`, `page_size`). Optional filters: `status`, `product_id`, `alert_type`.

### `GET /api/v1/alerts/{alert_id}`

Authenticated. Single alert in the caller's workspace. Foreign id → `404`.

### `POST /api/v1/alerts/{alert_id}/acknowledge`

Authenticated + CSRF. Open → acknowledged. Records actor and timestamp. Wrong status → `409`. Foreign id → `404`.

### `POST /api/v1/alerts/{alert_id}/resolve`

Authenticated + CSRF. Open or acknowledged → resolved (manual). Records actor and timestamp. Wrong status → `409`. Foreign id → `404`.

Notification rows may be created for `opened` / `escalated` with status `pending_delivery`. Delivery runs via job `notification.deliver` (SMTP). See `docs/NOTIFICATIONS.md`.

## Explanations

Plain-language explanations of **persisted** risk snapshots. Numbers on dashboards must still come from risk snapshots, not from explanation prose. Content follows master-prompt §12.4. `source` is `ai` or `fallback` (deterministic templates when OpenAI is unconfigured, capped, or invalid).

### `GET /api/v1/products/{product_id}/explanation`

Authenticated. Latest explanation for the product's latest snapshot, or a pending/unavailable placeholder. Foreign product → `404`.

### `POST /api/v1/products/{product_id}/explanation/generate`

Authenticated + CSRF. Rate-limited (`EXPLANATION_RATE_LIMIT_*`). Returns a cached explanation when `input_hash` matches. Otherwise persists deterministic fallback when OpenAI is not fully configured (or usage capped), or enqueues `explanation.generate` when live AI is allowed. Response: `{explanation?, status, message?, job_id?}`.

`429` `rate_limited` with header `Retry-After` (seconds ≥ 1). Blocked requests do not call OpenAI or enqueue jobs.

### `GET /api/v1/risk-snapshots/{snapshot_id}/explanation`

Authenticated. Explanation for one snapshot. Foreign id → `404`.

### `POST /api/v1/risk-snapshots/{snapshot_id}/explanation/generate`

Same auth, CSRF, rate limit, and `429`/`Retry-After` behaviour as the product generate route, scoped to the snapshot.

Live OpenAI requires key, model, both prices, and both monthly caps (`explanations_configured()`). See D-028.

## Jobs (infrastructure)

Enqueue and cancel are **not** exposed to business users. Application code uses `JobService.enqueue` / `cancel` (D-024). Allowlisted types include `system.ping`, `risk.recalculate_product`, `fx.refresh`, and `explanation.generate`.

## FX signals (global observations)

FX rows have no `workspace_id` (D-006). Authenticated owners may read status and enter rates; observations are shared process-wide.

### `GET /api/v1/fx/status`

Latest observation: `pair`, `available`, `stale`, `provider`, `rate`, `rate_type`, `observed_on`, `source`, `fetched_at`.

### `POST /api/v1/fx/manual`

Body: `rate` (>0), `observed_on`, `rate_type`, optional `note`. Requires CSRF. Source stored as `manual`.

### `POST /api/v1/fx/refresh`

Requires CSRF. When `FX_PROVIDER=manual`, does not call the network and keeps last good value. When `cbn_nfem`, fetches CBN NFEM and upserts by `(pair, rate_type, observed_on, source)`.

## Audit and AI usage (Stage 14)

Tenant-scoped reads. Workspace comes from the session only. No CSRF on these GET routes.

### `GET /api/v1/audit-logs`

Query: `page` (≥1), `page_size` (1–100, default 20), optional allowlisted filters `action`, `entity_type`. Ordered by `created_at` desc, `id` desc. Response: page of `{id, action, entity_type, entity_id?, actor?, before?, after?, request_id?, created_at}`. No mutation/delete endpoints.

### `GET /api/v1/ai-usage`

Current billing-period usage for the session workspace: `period_start`, `period_end`, `requests`, `prompt_tokens`, `completion_tokens`, `estimated_cost` (string decimal), `blocked_requests`, `token_cap`, `cost_cap`, `live_ai_allowed`. Caps may be `null` when unconfigured (live AI gated off).

## Operations (not a frontend workspace API)

### `GET /ops/jobs`

Operator queue summary. **Outside `/api/v1`.** Requires configured `OPS_TOKEN` and header `X-Ops-Token`. When `OPS_TOKEN` is empty, returns `404`. Wrong/missing token → `401`.

Response includes:

- `counts`: `{pending, running, succeeded, failed, cancelled}`
- `generated_at`
- `registered_job_types`
- `by_job_type`, `failed_by_job_type`
- `retry_exhausted`, `abandoned_running`
- `notifications`: status aggregates
- `deferred_reasons` (safe reason codes only)
- `smtp_related_failures`

Does not return recipient emails, message bodies, prompts, credentials, or raw exception traces. Frontend product UI must not call this endpoint.
