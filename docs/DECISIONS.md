# Decisions

Status labels: **Accepted**, **Assumed**, **Unresolved**, **Blocked**.

Dates are the day the decision was recorded. This file does not claim that missing master-prompt sections were recovered.

## D-001 — Missing master-prompt sections

**Status:** Accepted (gap record). **Date:** 2026-10-29.

`SUPPLYMIND_MASTER_BUILD_PROMPT.md` is 443 lines and ends at Section 13.2 (seasonality calendar). These referenced parts are absent:

- Section 14, including the ledger format and Section 14.6 (blockers)
- Section 15, including Section 15.3 (reference oracle procedure)
- Section 16 (ordered stages)
- Appendix A (condensed PRD)

The product brief PDF in the repository root was read in full. It is five pages and is the product-scope source.

What still governs implementation is the text that is present: Sections 1–13, the product brief, and this ledger. The stage list in `IMPLEMENTATION_PLAN.md` is **reconstructed** from those sources and from the backend-first instruction for this repository. It is not a transcription of Section 16.

Section 10.4 already says the reference oracle uses the same stock-out formula computed independently. Section 10.8 already states the backtest metrics. Those statements stand. The missing Section 15.3 procedure is not reconstructed beyond them.

## D-002 — Conflict resolutions between the brief and the master prompt

**Status:** Accepted. **Date:** 2026-10-29.

| Topic | Product brief | Master prompt | Resolution |
|---|---|---|---|
| Onboarding order | Company, products, vendors, risk factors | Company, vendors, products, optional sales history, risk factors, finish | Follow master prompt Section 4.3. Products and vendors both stay in scope. The product form may create a vendor inline. |
| Causal libraries | Names pgmpy/dowhy | networkx plus structural equations; adopt dowhy or pgmpy only after a later evaluation shows verified value | Follow the master prompt. Neither library is installed. |
| Naira rate | "Free, reliable public APIs" and unattended updates as acceptance criteria | Verify at least two live candidates in the signals stage; otherwise ship manual entry and mark auto-update blocked | Two candidates verified live (D-026). Default remains `manual`; `cbn_nfem` is optional. The brief's unattended-update acceptance criterion stays **unmet** on the default. |
| Pilot | 3–5 businesses for 4 weeks | Do not fabricate pilot results | Not an engineering stage. **Blocked** on a real pilot. |
| Build order vs UI | Early foundation includes screens | This repository's instruction is backend first | API contracts and tests come before frontend screens. |
| Purchasing | Suggestions now; automatic purchasing is out of v1 | No code path may purchase or send a purchase order | Aligned. Not built. |
| Public API product | Later, not a v1 priority | Explicit non-goal | Aligned. Not built. |

## D-003 — Working blocker rule

**Status:** Assumed substitute for missing Section 14.6. **Date:** 2026-10-29.

Stop and report when continuing would invent product behaviour, claim an unverified external integration works, or a required local dependency cannot be started. Record other engineering choices here and continue. This paragraph is not the text of Section 14.6.

## D-004 — UUID primary keys

**Status:** Accepted. **Date:** 2026-10-29.

Primary keys are UUID4 from the Python 3.12 standard library (`uuid.uuid7` is not available in 3.12). The master prompt allows UUID4 or UUID7. No extra UUID package is added. `supplymind.core.ids.new_id` is the only generator so a later UUID7 swap has one call site.

## D-005 — Quantities are fractional

**Status:** Accepted. **Date:** 2026-10-29.

Quantities use `NUMERIC(14,3)`. Money uses `NUMERIC(14,2)` plus a currency code. Section 7 gives these types and says integers would require a later stage decision. That stage text is missing, so the written default stands. Fractional goods remain representable.

## D-006 — Global rows versus tenant rows

**Status:** Accepted. **Date:** 2026-10-29.

`fx_rates` and `seasonal_events` have no `workspace_id`, matching Section 8.1.

`jobs.workspace_id` is nullable because an exchange-rate refresh is global. Tenant jobs must set `workspace_id`. Dedupe keys are globally unique among pending and running jobs, so a later job producer must include the workspace id in tenant dedupe keys.

`audit_log.workspace_id` is nullable. Section 9 requires sign-in and password-reset audit events, including attempts that have no workspace (unknown email, or a user row that does not yet have a membership). Workspace APIs must not return rows whose `workspace_id` is null. This is a deliberate exception to "tenant tables are NOT NULL".

## D-007 — Enumerations and names that the schema had to choose

**Status:** Assumed where noted. **Date:** 2026-10-29.

Stored as strings with database checks when the value set is stated in Sections 4.3, 8, or 10:

- Onboarding steps: `company`, `vendors`, `products`, `sales_history`, `risk_factors`, `finish`
- Membership role: `owner` only. A partial unique index allows one owner per workspace. Future roles can be added without allowing two owners.
- Product-vendor roles: `primary`, `backup`. At most one of each per product. The single backup follows the brief's singular "backup vendor". The same vendor cannot be linked twice, so the backup cannot equal the primary.
- Stock-adjustment reasons: the six values in Section 8.1
- CSV import and row statuses: the values in Section 8.1
- Order statuses: `open`, `delivered`, `cancelled`. A delivered order must have `actual_delivery_date`, and a non-delivered order must not.
- Alert statuses: `open`, `acknowledged`, `resolved`, `auto_resolved` (Section 10.7)
- Alert types: **Assumed** names `stockout_risk` and `reorder_point_reached`. The second string is the event named in Section 10.4. The first names the probability alert, which the prompt does not give a literal string.
- Risk bands and alert severity: `low`, `medium`, `high`, `critical`
- Confidence: `low`, `medium`, `high`
- Explanation source: `ai`, `fallback`
- Notification events: `opened`, `escalated`
- Job statuses: **Assumed** `pending`, `running`, `succeeded`, `failed`, plus Stage 7 `cancelled`. The partial unique index names the first two. “Retry scheduled” is represented as `pending` with `attempts > 0` and a future `run_at`, not a separate status. Terminal states are `succeeded`, `failed`, and `cancelled`.

Not checked in the database yet, because the allowed sets are not specified:

- `csv_imports.duplicate_policy`
- `csv_imports.date_format`
- `workspaces.size_band`
- `notifications.status`
- `fx_rates.rate_type` and `workspace_settings.fx_rate_type`
- `vendors` contact columns are **Assumed** as `contact_name`, `contact_email`, and `contact_phone`

`products.sku` uniqueness is `(workspace_id, lower(sku))` for every row, including archived products. Archived SKUs stay reserved.

Sales coverage may be more than one row per product. Overlap prevention is not a database constraint yet (**Unresolved**).

`fx_rates.pair` is constrained to `USD/NGN` for v1.

## D-008 — Workspace settings defaults

**Status:** Accepted, with one unresolved field. **Date:** 2026-10-29.

- Enabled risk factors default to an empty list. Stock position remains a non-optional driver in the engine spec; the three selectable factors start off until the business chooses them.
- Alert thresholds default to the Section 10.4 edges: medium `0.25`, high `0.50`, critical `0.80`, plus resolve hysteresis `0.05` from Section 10.7. These are configuration defaults, not calibrated truth.
- Notification cooldown defaults to 24 hours. Recipient emails start empty.
- Risk recalculation interval defaults to 60 minutes on the workspace, not as a second environment variable.
- `ai_monthly_token_cap` and `ai_monthly_cost_cap` are null. No cap number exists in either document (**Unresolved**). Null means live explanation calls stay disabled.
- `fx_delay_beta` is null and has no default. Section 11.3 forbids inventing β.
- `fx_rate_type` on the workspace is null until a rate type is verified and the owner chooses one. Observations store their own `rate_type`. Do not mix types in one series.

Lookback (56 days), demand half-life (14 days), and safety days (3) stay as future engine constants from Section 10. They are not columns yet.

## D-009 — Security defaults that the prompt requires to be configurable

**Status:** Assumed durations and names. **Date:** 2026-10-29.

The prompt requires server-side sessions, configurable absolute and idle timeouts, an HttpOnly cookie, `SameSite=Lax`, a CSRF header, and Argon2id. It does not state the timeout values or the cookie name.

- Absolute timeout: 12 hours
- Idle timeout: 1 hour
- Cookie name: `supplymind_session`
- CSRF header name: `X-CSRF-Token`
- Password length: 10 to 128 characters. The minimum is specified. The maximum is an operational limit so hashing cannot be fed an unbounded payload. A breach-list check is optional in the prompt and is not implemented.
- Application secrets must be at least 32 characters and must not be a known placeholder. Production also requires `SESSION_COOKIE_SECURE=true`, at least one `https://` frontend origin, and rejection of the local example database credential pair.
- Session tokens and reset tokens are stored only as SHA-256 hashes. Client IP addresses are stored only as HMAC-SHA256 using the application secret. Raw IPs are not stored.
- CSRF route enforcement is active as of Stage 2. See D-017. The earlier sentence that it was not wired is historical.
- In-process rate limiting is the v1 mechanism from Section 5. It does not coordinate across processes. No Redis limiter is added.
- `/docs` and `/openapi.json` are disabled when `APP_ENV=production`.

## D-010 — Configuration names

**Status:** Mixed. **Date:** 2026-10-29.

Names stated by the master prompt are used as stated: `DATABASE_URL`, `APP_ENV`, `OPENAI_MODEL`, `OPENAI_TIMEOUT_S`, `OPENAI_PRICE_INPUT_PER_M`, `OPENAI_PRICE_OUTPUT_PER_M`, `AI_SEND_PRODUCT_NAMES`.

`OPENAI_API_KEY` is the official SDK environment name for a credential the prompt requires the server to hold. It is not a hardcoded model or price.

These names are **Assumed** and documented in `.env.example`: `APP_SECRET`, `LOG_LEVEL`, `FRONTEND_ORIGINS`, session variables, `CSRF_HEADER_NAME`, AI cap variables, `CSV_MAX_BYTES`, `CSV_MAX_ROWS`, `FX_PROVIDER`, `FX_STALENESS_HOURS`, `FX_REFRESH_INTERVAL_HOURS`, the `SMTP_*` variables, Stage 7 `JOB_*` worker settings, and `OPS_TOKEN`.

`OPENAI_TIMEOUT_S` defaults to 30 seconds (**Assumed**). Model id and both prices default to unset. `AI_SEND_PRODUCT_NAMES` defaults to false, which is specified.

CSV limits default to 5 MB and 50,000 rows, which are specified. FX staleness defaults to 48 hours and refresh to 6 hours, which are specified. `FX_PROVIDER` accepts `manual` (default) or `cbn_nfem` (D-026).

SMTP is not required for process startup. Email is not implemented. Missing SMTP must surface as an explicit notification failure later, not as a pretended send.

## D-011 — Build backend and dependency timing

**Status:** Accepted. **Date:** 2026-10-29.

`uv` 0.11 scaffolds `uv_build`. This project uses that backend instead of adding hatchling. Python is constrained to `>=3.12,<3.13` because 3.12 is the locked runtime and newer versions are not tested.

Libraries are added in the stage that uses them. The platform stage does not install numpy, scipy, pandas, networkx, dowhy, pgmpy, the OpenAI SDK, or respx. `freezegun` is installed because the clock test uses it.

The initial Alembic revision creates tables from SQLAlchemy metadata and then adds append-only triggers. A test compares database metadata with the models after upgrade. Later schema changes must be new revisions. Do not edit `0001_initial_schema` after it has been applied outside a disposable database.

`stock_adjustments` and `audit_log` reject `UPDATE` and `DELETE` with triggers. `TRUNCATE` by the table owner is not blocked. No `ON DELETE CASCADE` foreign keys are used.

ORM `relationship()` attributes are deferred until the module that queries them is built. Foreign keys are already in the schema.

## D-012 — Local tooling gaps

**Status:** Accepted. **Date:** 2026-10-29.

GNU `make` is not installed on the development machine used for the foundation stage. `Makefile` is still the command contract, and CI calls it. Local verification runs the same commands directly and says so in the ledger.

Docker Desktop was installed and the engine service was stopped at inspection. Integration tests need PostgreSQL 16. If the daemon cannot be started, schema tests are **Blocked**, not skipped.

The tracked product README is `readme.Md`. On Windows that path is the repository README. It is updated in place and is not replaced.

## D-013 — Health routes

**Status:** Assumed names. **Date:** 2026-10-29.

`GET /health` is liveness and does not touch the database. `GET /ready` runs `SELECT 1` and returns 503 with `{"status": "unavailable"}` on failure, without returning the exception text. These are operational probes, not `/api/v1` product resources.

## D-014 — Frontend and deployment are not started

**Status:** Accepted. **Date:** 2026-10-29.

`frontend/` contains only the target directories and a status note. No React application, lockfile, or screens exist.

`deploy/dev` and `deploy/test` compose files start PostgreSQL 16. The dev file also starts Mailpit. `deploy/prod` is a status note. Caddy, backups, and a production image are **Proposed**, not written and not deployed.

## D-015 — Synchronous database sessions

**Status:** Accepted. **Date:** 2026-10-29.

The platform uses a synchronous SQLAlchemy engine and `Session`. Database handlers will be synchronous FastAPI functions so the event loop is not blocked. psycopg can do async I/O later without a migration if that becomes necessary. The schema does not depend on this choice.

## D-016 — Readable initial migration

**Status:** Accepted. **Date:** 2026-10-29.

Revision `0001_initial_schema` creates tables with `Base.metadata.create_all` and then installs append-only triggers in explicit SQL. The schema test fails if reflected metadata drifts from the models. A later change is a new revision. This revision stays as is once any non-disposable database has applied it. It was chosen so the migration cannot list a different shape from the models. The table list is still visible in `modules/*/models.py`.

## D-017 — Stage 2 identity, sessions, and workspace context

**Status:** Accepted, with assumed values marked below. **Date:** 2026-10-29.

Stage 2 keeps the synchronous SQLAlchemy session from D-015. The stage prompt's mention of an async engine is not followed; converting the working engine would be a new architecture.

Registration creates the user, workspace (`Africa/Lagos`, `NGN`, onboarding step `company`), owner membership, and workspace settings in one transaction, then a server session. The response sets the session cookie and returns a CSRF token. A failed registration rolls the transaction back. Duplicate emails, including case variants, return `409` with a message that does not say the email is taken. The status code still differs from success, so a caller can observe that the details were rejected.

Login returns the same `401` body for an unknown email, a wrong password, an inactive user, a malformed password hash, and a user with no single owner membership. Unknown and inactive accounts run a dummy Argon2 verification. Login revokes only the session cookie that was presented, then issues a new one. Other devices stay signed in until `POST /api/v1/auth/sessions/revoke`.

Sessions store SHA-256 token and CSRF hashes. Idle timeout uses `last_seen_at` and the injected clock. Absolute timeout uses `expires_at` set at creation and is not extended by activity. Cookies are `HttpOnly`, `SameSite` from settings (default `lax`), `Path=/`, no `Domain`, and `Secure` only when `SESSION_COOKIE_SECURE` is true. Production still refuses to start unless that flag is true.

CSRF is required on unsafe methods for cookie-authenticated routes. `require_csrf` compares the configured header with the session's CSRF hash. `GET /api/v1/auth/csrf` rotates that secret. These routes are the only unsafe exceptions, because they have no session-bound token yet: `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/password-resets`, and `POST /api/v1/auth/password-resets/confirm`. A unit test fails if another unsafe `/api/v1` route is neither exempt nor protected.

The workspace id comes from the session user's single owner membership. Zero memberships, or more than one, fail closed with `403`. Client `workspace_id` fields are rejected on write models (`extra=forbid`). Query parameters are not read. Workspace settings in this stage expose notification recipients and cooldown only. Risk-engine fields stay at schema defaults and are not in the API.

Password reset stores a single-use SHA-256 token for `PASSWORD_RESET_TTL_MINUTES` (default 30, assumed). The HTTP request always returns `204` and never returns the token. Email delivery is not implemented; Stage 13 owns SMTP. Until then a person cannot receive a reset token. Confirm revokes every session for that user. Email verification is not implemented. `email_verified_at` stays null, and later notification code must not treat an account as verified.

Signup, login, and password reset use the existing in-process limiter. Defaults are 20 attempts per 10 minutes per socket address, separate buckets (assumed). The limiter does not cross processes. The client address is `request.client.host`, not `X-Forwarded-For`.

Argon2id parameters are settings. Defaults are the library's RFC 9106 low-memory profile: time cost 3, memory 65536 KiB, parallelism 4. Tests lower the cost so the suite can finish; production defaults stay at that profile. No breach-list check is called.

Account tables are not tenant tables. `AccountRepository` and `AuditRepository.append` do not take a `TenantContext`. `create_owner_workspace` creates the tenant and does not accept a client workspace id. Later workspace reads and updates go through `WorkspaceRepository`, which requires `TenantContext`. No migration was added. `0001_initial_schema` was not edited.

Application-layer tenancy is not PostgreSQL row-level security. The full Section 9 isolation suite for products, vendors, orders, imports, sales, alerts, snapshots, explanations, usage, and notifications is a gate for the stages that add those routes. A test already fails if a new non-auth `/api/v1` route has no isolation entry. Settings are covered now.

Email shape is assumed: trimmed, casefolded, one `@`, and a dotted domain. Notification cooldown is 1–168 hours. At most 20 recipient emails are stored. Those bounds are not in the master prompt.

## D-018 — Stage 3 catalog archive, stock create, and relationships

**Status:** Accepted, with assumed operational bounds marked below. **Date:** 2026-10-29.

No new Alembic revision. The Stage 1 schema already has `vendors`, `products`, `product_vendors`, case-insensitive SKU uniqueness, composite FKs, and one-primary / one-backup partial unique indexes.

Routes are plural nouns under `/api/v1`: `/vendors`, `/products`, and `/products/{id}/vendors/{role}` for primary/backup assignment. Role is a path parameter. The body for assign carries only `vendor_id`.

`current_stock` may be set on create only. Product PATCH rejects `current_stock`. Create writes the products column. Stage 4 superseded the “no ledger row on create” behaviour: see D-019. Opening balances created before Stage 4 are baselined by migration `0002_stock_ledger_baseline`, not reconstructed as historical movements.

Vendor archive is soft. Archiving a vendor that is still primary or backup for any **active** product returns `409` `vendor_in_use`. Links are not deleted. After the linked products are archived (or the role is removed), the vendor may be archived. Product archive is soft and leaves links in place. Repeat archive is idempotent. Restore is not implemented.

Lists exclude archived rows unless `include_archived=true`. `GET` by id returns archived rows in the caller's workspace. Archived SKUs remain unique per workspace.

Lead time is limited to 0–3650 days at the API (**Assumed** operational cap; the database only requires ≥ 0). Contact fields are the assumed Stage 1 columns. Unit cost requires a three-letter currency when present.

Concurrent primary assignment is resolved by the partial unique index; losers surface as `409` `product_vendor_conflict` after IntegrityError.

## D-019 — Stage 4 stock ledger, opening stock, and negative-stock policy

**Status:** Accepted. **Date:** 2026-10-29.

Migration `0002_stock_ledger_baseline` (revises `0001_initial_schema`) adds nonnegative checks on `products.current_stock` and `stock_adjustments.balance_after`, a partial unique index so each product has at most one `reason=initial` row, and an idempotent backfill: products with no ledger rows receive one baseline `initial` entry (`delta` = `balance_after` = current quantity, `source_ref` = `stage4_backfill`, note stating it is a Stage 4 baseline). Quantities are unchanged. Downgrade drops the index and check constraints and keeps baseline rows.

Product create always inserts that sole `initial` row in the same transaction as the product, including when opening stock is omitted or zero. Public `POST …/stock-adjustments` rejects `initial`. Zero deltas are rejected. `receipt` must be positive; `sale_deduction` and `damage` must be negative; `correction` and `manual_count` are signed deltas (not absolute counts).

Negative resulting stock is rejected with `409` `insufficient_stock` (conservative Stage 4 rule; the master prompt did not specify clamp-to-zero). Adjustments use `FOR UPDATE` on the product row. `source_ref` is not an idempotency key for this endpoint. `GET …/stock` reports `ok` / `uninitialized` / `mismatch` and never auto-repairs. Append-only enforcement remains the Stage 1 triggers plus repository shape; no ledger edit/delete API.

## D-020 — Business onboarding gates and company profile

**Status:** Accepted. **Date:** 2026-12-07.

PRD build-order item 2 (onboarding wizard) and master-prompt §4.3 required company → vendors → products → sales history → risk factors → finish. Stages 2–4 already had accounts, vendors, products, and stock, but workspace PATCH only renamed the company, settings omitted `enabled_risk_factors`, and `onboarding_step` never advanced.

No migration. Existing columns are used. Currency remains `NGN` and timezone remains `Africa/Lagos` on this surface (registration defaults; not editable here).

`PATCH /api/v1/workspace` accepts any non-empty subset of `name`, `industry`, `size_band`. Null clears `industry` / `size_band`. Leaving the company step requires non-blank name, industry, and size_band.

`GET|POST /api/v1/onboarding[/advance]` is the wizard state machine. Advance is one step only. Gates: company profile complete; ≥1 active vendor; ≥1 active product with a primary vendor; sales history always advanceable (CSV still Stage 6); risk factors may be an empty selection. Completing into `finish` sets `onboarding_completed_at`. Repeat advance after completion returns `409` `onboarding_completed`.

`GET|PATCH /api/v1/workspace/settings` now includes `enabled_risk_factors` (`vendor_reliability`, `fx_rate`, `seasonality`), deduped and ordered. Notification prefs remain replaceable independently. Alert thresholds, AI caps, and FX β stay out of this API.

## D-021 — Sales CSV import format, duplicates, and stock deduction

**Status:** Accepted. **Date:** 2026-12-07.

The product roadmap prioritizes sales history before order tracking because demand estimation needs sales data. This stage is **Stage 5** in the operator roadmap (sales import). The earlier reconstructed ledger had listed orders before sales; that order is superseded here for product reasons. Orders remain the next stage.

No Alembic revision. Existing `csv_imports`, `csv_import_rows`, `sales_daily`, and `sales_coverage` tables are used.

**CSV format:** UTF-8 (BOM allowed). Required headers `sku`, `sale_date`, `quantity` (case-insensitive). `sale_date` uses `date_format=iso` (`YYYY-MM-DD`) only in this stage. Quantities use `NUMERIC(14,3)` non-negative rules. Max size/rows from `CSV_MAX_BYTES` / `CSV_MAX_ROWS`.

**Flow:** multipart upload parses synchronously into staged rows and sets status `previewed` (or `failed`). Commit is idempotent when already `committed`. Within-file duplicate sku+date → row status `duplicate`. Unknown/archived SKU → `unknown_sku`.

**duplicate_policy** on commit against existing `sales_daily`: `skip` (default), `replace`, or `reject` (`409` `sales_duplicate`). Same-file content (`file_sha256`) already present in uploaded/previewed/committed state → `409` `duplicate_import_file`.

**deduct_from_stock** defaults false. When true, commit writes `sale_deduction` ledger entries with `source_ref=csv_import:{id}:{product_id}:{sale_date}` (and, on replace reversal, `csv_import_reverse:{id}:{product_id}:{sale_date}`). Insufficient stock rolls back the whole commit.

**Replace + deduct_from_stock (resolved 2026-12-07):** when a commit with `duplicate_policy=replace` and `deduct_from_stock=true` overwrites a prior `sales_daily` row whose owning import also deducted stock, the commit appends (1) a positive `correction` ledger entry restoring the prior deducted quantity, then (2) a new `sale_deduction` for the replacement quantity. The ledger stays append-only; prior rows are not updated or deleted. Commit remains idempotent once the import is `committed`. If the prior import did not deduct, only the new deduction (if any) is applied. Replace without `deduct_from_stock` still does not reverse a prior deduction (limitation: stock is only corrected when the replacing import also deducts).

**Coverage:** one expanded `sales_coverage` row per product (min/max of committed dates). Overlap across multiple coverage rows remains unresolved at the DB layer (D-007).

## D-022 — python-multipart for CSV upload

**Status:** Accepted. **Date:** 2026-12-07.

FastAPI multipart form/file parsing requires `python-multipart`. Added as a runtime dependency for `POST /api/v1/sales-imports`. No alternative without inventing a non-multipart upload path contrary to Section 7.

## D-023 — Orders, receipts, and vendor delivery performance

**Status:** Accepted. **Date:** 2026-12-07.

Stage 6 records vendor orders for delivery-performance measurement. It is not a procurement system: no approvals, payments, accounting, or automatic purchasing.

**Schema:** existing `orders` / `order_lines` from `0001`. Migration `0003_order_line_constraints` adds `CHECK (qty_received <= qty_ordered)` and `UNIQUE (workspace_id, order_id, product_id)`.

**Lifecycle:** create → `open`; receipts accumulate `qty_received` and append `receipt` ledger rows in one transaction; order becomes `delivered` when fully received (or `complete=true` with all lines filled) and then requires `actual_delivery_date` (default today); `cancel` only while `open` and with zero receipts.

**Partial delivery:** multiple receipt posts allowed while outstanding > 0. Over-receipt → `409` `receipt_exceeds_ordered`.

**Reliability:** `GET /api/v1/vendors/{id}/delivery-performance` returns per-delivered-order observations (lead time, lateness, on-time) plus aggregates. `evidence_status` is `insufficient` when delivered_order_count < 5, else `sufficient`. Aggregates are null only when count is 0. No single opaque “score” is invented from sparse data.

**Out of scope:** purchase workflows, reversing receipts, editing delivered history, linking reliability into the risk engine (Stage 8+).

## D-024 — PostgreSQL job queue and worker process

**Status:** Accepted. **Date:** 2026-12-07.

Stage 7 implements background jobs without Redis, Celery, or a message broker. The existing `jobs` table is the source of truth. Claiming uses `FOR UPDATE SKIP LOCKED` ordered by `priority` ascending then `run_at`.

**Schema additions (`0004_jobs_worker_columns`):** `max_attempts`, `priority` (lower runs first; default 100), `started_at`, `completed_at`, status value `cancelled`. `dedupe_key` remains uniquely constrained among `pending`/`running` rows.

**Lifecycle:** enqueue → `pending`; claim → `running` (increments `attempts`); success → `succeeded`; transient failure → `pending` with backoff on `run_at` until `attempts >= max_attempts` then `failed`; `PermanentJobError` → `failed` immediately; cancel only from `pending` → `cancelled`. Abandoned `running` rows with stale `locked_at` return to `pending`.

**Handlers:** allowlisted registry only. Stage 7 ships `system.ping`; Stage 8 adds `risk.recalculate_product`. Unknown types and invalid payloads are rejected at enqueue. Handlers must be idempotent; the worker rolls back the handler session on failure so partial writes do not commit.

**Security:** no business-user enqueue/cancel HTTP API. `GET /ops/jobs` requires `OPS_TOKEN` via `X-Ops-Token`; when unset, the route returns `404`. Tenant jobs require `workspace_id`; tenant dedupe keys must include the workspace id (D-006). Logs carry `job_id` / `request_id` and must not embed secrets in payloads.

**Worker:** `python -m supplymind.worker` or console script `supplymind-worker`. Settings: `JOB_MAX_ATTEMPTS`, `JOB_DEFAULT_PRIORITY`, `JOB_RETRY_BASE_SECONDS`, `JOB_RETRY_MAX_SECONDS`, `JOB_POLL_INTERVAL_SECONDS`, `JOB_LOCK_TIMEOUT_SECONDS`, `JOB_BATCH_SIZE`, `OPS_TOKEN`.

## D-025 — Baseline risk engine (`baseline-1.0.0`)

**Status:** Accepted. **Date:** 2026-12-09.

Stage 8 implements master-prompt Section 10 layers 1–2 (deterministic + statistical). Formulas live in `docs/RISK_ENGINE.md` and `modules/risk/`. Dependencies added: `numpy`, `scipy` (normal CDF).

**Outputs:** `risk_snapshots` with nullable `stockout_probability` when evidence is insufficient (`n_covered < 14` or missing primary vendor/lead). Band edges come from workspace `alert_thresholds` (defaults 0.25/0.50/0.80) and are **not** calibrated truth. Confidence follows Section 10.6; vendor `n < 5` caps confidence at medium. `inputs_hash` prevents duplicate snapshots.

**Arrival:** open-order expected date + lateness (empirical if `n_vendor ≥ 5`, else on-time); otherwise empirical lead or `typical_lead_time_days`. Seasonality `m = 1`. Causal contributions are placeholders (`method: baseline_v1_no_shapley`).

**Jobs:** `risk.recalculate_product` (workspace-required). Stock adjustments, sales commits, and order create/receipt/cancel enqueue with dedupe `{workspace_id}:risk:product:{product_id}`; enqueue failure does not fail the business mutation.

**API:** `GET /risk-snapshots`, `GET|POST /products/{id}/risk[/history|/recalculate]`. No business enqueue of arbitrary jobs.

**Interpretation:** `stockout_probability` is a model-based estimate under independent daily demand and a normal approximation—not a calibrated real-world frequency. UI guidance (percentage only when confidence ≥ medium) is documented for later frontend work.

**Superseded in part by D-026** for engine version, seasonality/FX, and Shapley contributions. Stage 8 formulas for demand/probability remain.

## D-026 — Stage 9 seasonality, FX, and causal Shapley (`causal-1.0.0`)

**Status:** Accepted. **Date:** 2026-12-10.

The Stage 9 execution brief combines plan Stages 9 and 10 (signals + causal). Engine version becomes `causal-1.0.0`; DAG `causal-dag-v1`.

**Seasonality:** Versioned dataset `nigeria_seasonal_events_v1.json` (seeded by migration `0005`). `events_overlapping(start, end)` is inclusive on both ends. Demand uplift comes only from product history with shrinkage `n/(n+k)`, `k=2`. Calendar never invents multipliers. Unverified lunar/school rows are flagged `needs_verification`.

**FX evaluation (live, 2026-12-10):** CBN NFEM API and ExchangeRate-API open endpoint both returned HTTP 200. CBN NFEM is preferred (`official_nfem`). ExchangeRate-API mid-market rates are documented but not mixed into the CBN series. See `docs/FX_PROVIDER_EVALUATION.md`. `FX_PROVIDER` may be `manual` (default) or `cbn_nfem`. `httpx` is a runtime dependency for the CBN adapter. Manual entry API: `POST /api/v1/fx/manual`. Refresh job: `fx.refresh`.

**Causal:** Exact Shapley over enabled quantifiable factors. Vendor empirical lateness applies only when `vendor_reliability` is enabled and `n≥5` (disabling forces on-time). FX delay only for `imports_goods` with fresh FX and configured/estimated β. No default β.

**Libraries:** `dowhy` and `pgmpy` were evaluated and **not** added. Exact enumeration for n≤3 and a deterministic shuffled-FX placebo meet Section 11 without a measured gain from those packages.

**Settings API:** `GET|PATCH /workspace/settings` now includes optional `fx_delay_beta` and `fx_rate_type` (owner assumption / preferred type).

## D-027 — Alert lifecycle (Stage 11)

**Status:** Accepted. **Date:** 2026-12-10.

**Thresholds:** Create `stockout_risk` for `medium` / `high` / `critical` only (not `low`, null probability, or insufficient evidence). `reorder_point_reached` is independent when the snapshot evidence flag is true.

**Hysteresis:** Persist `triggering_band` at open. Auto-resolve stock-out when `P <= lower_edge(triggering_band) - resolve_hysteresis` (default `0.05` from workspace `alert_thresholds`). Do not reopen historical rows; a later qualifying risk creates a new alert. Reorder alerts do not use probability hysteresis.

**Escalation:** Update the active alert on severity increase; emit one notification per step via `event_key` (`escalated:{from}:{to}`). Same-severity recalculation emits nothing. Uniqueness is `(alert_id, event_key, recipient)` (migration `0006`), replacing `(alert_id, event, recipient)`.

**Cooldown:** Default 24h per product for **opened** notifications. Opening at `critical` bypasses cooldown. Escalation rows always record (idempotent `event_key`) so medium→high→critical yields two escalation records.

**Delivery:** Stage 11 creates notification rows with `status=pending_delivery` and `last_error=delivery_deferred_until_stage_13`. No SMTP jobs. Stage 13 owns delivery.

**Risk integration:** `RiskService.recalculate` syncs alerts after new snapshots and on `inputs_hash` reuse, inside the same transaction.

**API:** `GET /alerts`, `GET /alerts/{id}`, `POST .../acknowledge`, `POST .../resolve` (CSRF on mutations). Isolation covered by `test_alerts_are_isolated`.

## D-028 — Stage 12 OpenAI explanation layer

**Status:** Accepted, with live verification pending. **Date:** 2026-12-10.

**Boundary:** The risk engine remains the only source of numerical truth. OpenAI (official Python SDK) produces prose from a backend-built §12.2 request. Deterministic fallback templates are ordinary application logic, not a local model.

**Schema:** Master-prompt §12.4 is authoritative (`summary`, `factors`, `explanation`, `recommended_action`, `warnings`). The audit-brief alternate field names were not adopted.

**`suggested_reorder_qty`:** Present in §12.2 example but **no verified formula exists** in the risk engine or product brief. Stage 12 omits the field (`null` / excluded from payload) rather than inventing a quantity. A later stage may define the formula and include it.

**Model id / prices:** Not hard-coded. Live OpenAI requires `explanations_configured()`: API key, `OPENAI_MODEL`, both token prices, and both monthly caps. **No verified production model id was recorded this session** — operators must set `OPENAI_MODEL` from current OpenAI docs. Live calls remain **UNVERIFIED** until that configuration is supplied and tested outside CI.

**Caps (D-008):** Still unresolved as a product number. Env/workspace caps stay null by default → live AI stays disabled; generate returns deterministic fallback. When caps and prices are configured, `ai_usage` records tokens/cost and blocks further AI calls when exceeded (`blocked_requests`).

**Jobs:** `explanation.generate` runs OpenAI off the request path. Unconfigured/cap-blocked paths persist fallback synchronously without enqueueing a failing job.

**Privacy:** §12.3 — no emails, company/vendor names, or free-text notes. Product names only when `AI_SEND_PRODUCT_NAMES=true`.

## D-029 — Stage 13 SMTP notification delivery

**Status:** Accepted. **Date:** 2026-12-10.

**Provider:** `EmailProvider` with `SmtpEmailProvider` (`aiosmtplib`) and `DisabledEmailProvider`. Delivery is off unless `SMTP_ENABLED=true` and both `SMTP_HOST` and `SMTP_FROM` are set. TLS: `SMTP_TLS_MODE` = `none` | `starttls` | `implicit`; when unset, `SMTP_USE_TLS` maps true→starttls and false→none. Mailpit local defaults use `none` on port 1025.

**States:** `pending_delivery` → `sending` → `sent` | `deferred` | `failed`. Abandoned `sending` (stale `updated_at`) recovers to `pending_delivery`. No new notification columns; attempts / last_error / provider_message_id / next_attempt_at reused.

**Jobs:** `notification.deliver` payload `{notification_id}`; dedupe `{workspace_id}:notification:deliver:{id}`. Enqueued only after the notification row is committed (from risk recalculation). SMTP is never on the risk request path.

**Cooldown:** Send-time per-product cooldown (default 24h from workspace prefs) based on last **sent** notification for that product. Critical opened and escalation keys ending in `:critical` bypass. Non-bypass notifications become `deferred` with `last_error=cooldown_active` and `next_attempt_at` — not silently dropped. Advisory `pg_advisory_xact_lock` serializes concurrent delivery for the same product. Stage 11 record-time opened suppression is superseded: alert sync always records rows (D-027 delivery note updated by this decision).

**Verification:** Table `notification_recipients` (migration `0007`). Distinct from `users.email_verified_at`. Unverified recipients defer (`recipient_unverified`). Replacing prefs emails removes old recipient rows (invalidates verification). Tokens are hashed, TTL via `EMAIL_VERIFICATION_TTL_MINUTES`.

**Password reset:** Same SMTP provider; HTTP still returns 204 without tokens. Reset mail is outside alert cooldown.

**Exactly-once:** Not claimed. Crash after SMTP accept and before `sent` may re-attempt; completed `sent` rows are never resent.

**No conflict with master §5 / §9.2 / §10.7:** SMTP provider interface, Mailpit locally, cooldown except critical escalation — followed. Risk engine and explanation layer unchanged.

## D-030 — Explanation generate rate limits (Stage 14)

**Status:** Accepted. **Date:** 2026-12-10.

**Policy:** Both explanation-generation POST routes share the existing in-process `InMemoryRateLimiter`. Bucket key is `explanation:{user_id}:{socket_ip}`. Defaults: 30 attempts / 600 seconds (`EXPLANATION_RATE_LIMIT_*`). Exceeded requests raise `AppError` `rate_limited` (HTTP 429) with `Retry-After` derived from the oldest event in the window. The dependency runs before the handler, so blocked calls neither enqueue jobs nor invoke OpenAI nor mutate usage meters.

**Architecture:** Single-process only (same as auth limits). No Redis. Multi-replica deployments need shared state later.

## D-031 — AI usage-cap audit events (Stage 14)

**Status:** Accepted. **Date:** 2026-12-10.

`UsageGate.record_blocked()` increments `ai_usage.blocked_requests` and appends `audit_log` action `ai_cap_blocked` in the same session. Payload includes period, blocked count, and configured caps only — no prompts, keys, or provider credentials. Actor and request id come from the explanation service / worker context when available.

## D-032 — Audit-log and AI-usage read APIs (Stage 14)

**Status:** Accepted. **Date:** 2026-12-10.

`GET /api/v1/audit-logs` and `GET /api/v1/ai-usage` are tenant-scoped reads from authenticated `TenantContext`. No client workspace id is authoritative. Audit list uses page/`page_size` ≤ 100, deterministic `created_at desc, id desc`, and allowlisted filters `action` / `entity_type` only. No audit write/delete HTTP APIs. AI usage returns current billing-period counters plus effective caps (null when unconfigured) without inventing values.

## D-033 — Ops job/notification summary and worker liveness (Stage 14)

**Status:** Accepted. **Date:** 2026-12-10.

`GET /ops/jobs` (ops-token gated) returns aggregate job counts by status and type, retry-exhausted and abandoned-running counts, notification status aggregates, safe deferred reason codes, and SMTP-related failure counts. No recipient emails, message bodies, prompts, or credentials. No new operational tables.

**Worker liveness:** Not implemented as a heartbeat in this stage. `/health` proves the API process; `/ready` proves DB connectivity. Neither proves the worker is claiming jobs. Operators detect a stopped worker via rising `pending` / `abandoned_running` on `/ops/jobs`, worker process logs, and stale `locked_at` on running jobs. A future heartbeat would need a durable worker-presence row or similar without Redis.

## D-034 — Proxy trust and rate-limiter deployment (Stage 14)

**Status:** Accepted. **Date:** 2026-12-10.

Rate-limit keys continue to use the socket peer IP. `X-Forwarded-For` remains untrusted. Trusted-proxy client-IP extraction is deferred until a reverse-proxy deployment is configured. Documentation lives in `docs/SECURITY.md`. Multi-process shared limiting remains out of scope (no Redis).

## D-035 — OpenAPI freeze policy (Stage 15)

**Status:** Accepted. **Date:** 2026-12-10.

The FastAPI application remains the source of truth. `scripts/export_openapi.py` writes a deterministic `docs/openapi.json` (sorted keys, trailing newline). CI fails when the committed artifact drifts from `build_openapi_schema(app)`. Production continues to hide live `/openapi.json` (`APP_ENV=production`); the committed file is the contract for clients and generators.

## D-036 — Cookie, CSRF, and ops security in OpenAPI (Stage 15)

**Status:** Accepted. **Date:** 2026-12-10.

OpenAPI `components.securitySchemes` documents:

- `SessionCookie` — apiKey in cookie named `SESSION_COOKIE_NAME` (default `supplymind_session`)
- `CsrfHeader` — apiKey in header named `CSRF_HEADER_NAME` (default `X-CSRF-Token`)
- `OpsToken` — apiKey in header `X-Ops-Token` for `/ops/jobs`

Security requirements are applied from route dependency inspection (`get_auth_context`, `require_csrf`). GET routes do not advertise CSRF. Public auth/recovery routes advertise empty `security`. Documenting schemes does not replace runtime enforcement.

Register/login document a `Set-Cookie` response header without example cookie values. Explanation generate `429` responses document `Retry-After`. `/ops/jobs` documents 401/404.

## D-037 — Decimal JSON / OpenAPI representation (Stage 15)

**Status:** Accepted. **Date:** 2026-12-10.

**Measured:** FastAPI `response_model` JSON already encodes Pydantic `Decimal` fields as **strings**. Request bodies historically accept number or string via Pydantic. Default OpenAPI schema emitted `number | string` (and optional `null`), which was misleading for clients.

**Policy:** Contract documents Decimals as JSON **strings** (exact fixed-point for quantities and money). OpenAPI post-processing in `api/openapi.py` normalizes Decimal-like `anyOf` unions to `string` (or `string | null`). Runtime request acceptance of numeric JSON is unchanged; no database type changes. Prefer string decimals in new clients (D-005 remains the storage rule).

## D-038 — Operations API in the frozen contract (Stage 15)

**Status:** Accepted. **Date:** 2026-12-10.

`/ops/jobs`, `/health`, and `/ready` remain in `docs/openapi.json` because they are real application routes. They are not tenant workspace APIs. Frontend Stage 16 must not treat `/ops/jobs` as a product endpoint; it requires `X-Ops-Token`.

## D-039 — TypeScript generation and CI drift (Stage 15)

**Status:** Accepted. **Date:** 2026-12-10.

Tool: `openapi-typescript@7.10.1` (pinned in `frontend/package-lock.json`). Input: `docs/openapi.json`. Output: `frontend/src/api/schema.d.ts` (committed, never hand-edited). Minimal frontend package exists solely for generation. CI runs OpenAPI drift (`scripts/check_openapi_drift.py`) and `npm run check:api`. No React screens, routers, or state libraries in Stage 15.

## D-040 — Next.js App Router as canonical frontend (Stage 16 start)

**Status:** Accepted. **Date:** 2026-12-10.

**Context:** The master prompt listed Vite + React 18. A separately designed Next.js landing (`newfrontend/`) became the approved visual foundation. Stage 15 already owned `frontend/` for OpenAPI TypeScript contracts.

**Decision:** Integrate the Next.js App Router application into canonical `frontend/`. Preserve `src/api/schema.d.ts`, `scripts/compare-schema.mjs`, `generate:api`, `check:api`, and CI drift. Do not hand-edit generated contracts. Cookie sessions with in-memory CSRF; no session tokens in `localStorage`.

**Local API access (follow-on):** Prefer empty `NEXT_PUBLIC_API_BASE_URL` so the browser calls same-origin `/api/*`, rewritten by Next to `SUPPLYMIND_API_ORIGIN` (default `http://127.0.0.1:8000`). Direct browser→`:8000` with mismatched `localhost` vs `127.0.0.1` page hosts drops `SameSite=Lax` session cookies on credentialed fetch (login 200, `/auth/me` 401).

**Scope of this change:** Landing page design preserved; public `/sign-in` and `/sign-up` wired to existing auth routes; `/app` workspace UI.

**Follow-on (same decision, consolidation):** Claude’s dashboard from `supplymind-with-dashboard/frontend` was merged into canonical `frontend/` under `/app/*` as a **labelled demo prototype** (not session-gated, not backend-connected). Landing content matched `newfrontend/` byte-for-byte with the dashboard package’s marketing files; the richer canonical landing (auth links) was kept. After a successful production build and route verification, redundant `newfrontend/` and `supplymind-with-dashboard/` directories are removed.

**Dependency pins:** Prefer installable Next 15/16 + React 19 + Tailwind v4 as resolved by npm; keep `openapi-typescript@7.10.1` and TypeScript 5.x (TypeScript 7 was requested by the design scaffold but is not required for contracts).

## D-042 — Platform administration (separate from workspace membership)

**Status:** Accepted. **Date:** 2026-12-11.

**Decision:** Platform administrators are marked with `users.is_platform_admin` (default false). Provisioning is operator-only via `python -m supplymind.cli.grant_platform_admin <email>` — no public signup. Authorization uses `PlatformAdminContext` / `get_platform_admin_context`, independent of `MembershipRole` and `AuthContext`. Workspace suspension uses `workspaces.suspended_at` / `suspended_reason` / `suspended_by_user_id` and is enforced in `get_auth_context` (`workspace_suspended`). APIs live under `/api/v1/platform-admin/*` with cookie session + CSRF (`require_platform_csrf`). Frontend `/admin/*` uses `AdminGate` (not `WorkspaceGate`). `/ops/jobs` and `OPS_TOKEN` remain server-only and are not used by the browser. Worker liveness uses `worker_heartbeats` updated by the job worker.

**Not in scope:** Billing/subscriptions; browser editing of provider secrets; promoting workspace owners via registration.

## D-041 — Gemini explanation adapter (configuration-driven)

**Status:** Accepted. **Date:** 2026-12-10.

**Context:** Stage 12 shipped OpenAI + deterministic fallback. Product testing needs an alternate free-tier-capable provider without replacing the explanation architecture.

**Decision:** Add `AI_PROVIDER=openai|gemini` (default `openai`). Gemini uses the official `google-genai` SDK behind `GeminiExplanationProvider`, the same `ExplanationContent` validation, usage caps, metering (`OPENAI_PRICE_*` as generic token prices until separate Gemini prices exist), circuit breaker, and fallback. Secrets: `GEMINI_API_KEY`, `GEMINI_MODEL` — backend-only. No model id is hard-coded. OpenAI adapter remains. Business users cannot select providers from the UI.

**Live verification:** Model availability and live Gemini connectivity remain **UNVERIFIED** until an operator sets a documented free-tier model id and runs a non-CI smoke test. Mocked unit tests prove contract handling only.

**Not in scope:** Platform admin APIs, reports API, proprietary ML, frontend provider pickers.

## D-043 — Platform-admin dashboard visual redesign (Omnipure design reference)

**Status:** Accepted. **Date:** 2026-12-11.

**Context:** The platform-admin dashboard (`/admin/*`, D-042) was required to be redesigned to the visual language of the Omnipure admin dashboard. Two references were named as mandatory: `design_guide.md` (design system) and the Omnipure dashboard screenshots (primary visual acceptance target).

**Measured finding:** `design_guide.md` exists at the repository root and was read in full. **The Omnipure screenshots are not present anywhere in the workspace** — a repository-wide search for image assets returned only `node_modules/` and `.venv/` library icons. The screenshots could not be inspected, so a pixel-for-pixel comparison against them was not possible. The `design_guide.md` tokens were treated as the authoritative source. This gap is recorded, not concealed.

**Decision:** Apply the design system on the **platform-admin surface only**:

- Palette tokens in `frontend/src/app/globals.css` `@theme`: `--color-primary #0006b2`, `--color-primary-hover #00058a`, `--color-primary-light #eef0ff`, `--color-accent #d2b48c`, `--color-accent-hover #b8986c`, `--color-accent-light #f5efe6`, `--color-canvas #f4f6f8`, `--color-input #f3f4f6`, `--color-deep #2d0573`, `--color-steel #555555`, plus `success/danger/info/warning` and their `-soft` variants.
- Typography: `--font-primary` Mulish (UI), `--font-secondary` Inter (headings), `--font-mono` for metrics/IDs.
- Shell: light sidebar (`bg-white/85 backdrop-blur`), active nav item as a solid-primary pill with rounded corners and a soft shadow, sticky header (60px mobile / 68px desktop), content max-width `1600px`, radius ~`0.75rem`, layered soft shadows and fine borders.
- A reusable admin component set (shell, sidebar, header, breadcrumbs, page header, metric card, status badge, table, toolbar, search, filter, pagination, modal, confirm dialog, empty/loading/error states, activity feed, health indicator) built without adding new dependencies.
- Honest availability: endpoints that do not exist render an explicit unavailable state (`UnavailableNotice`); unmeasured values are labelled (e.g. "Not measured", "Unavailable", "Snapshot") and are never presented as healthy.

**Scope boundary:** `/admin/*` only. The business workspace (`/app/*`), landing, sign-in, and sign-up are out of scope and were not redesigned.

**Unverified:** Pixel/visual parity against the Omnipure screenshots is **unverified** because the screenshots were absent. Layout was inspected in a real browser at 1440/834/390 widths.
