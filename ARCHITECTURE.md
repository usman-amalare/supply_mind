# Architecture

**Status:** the boundaries below are the locked design from master-prompt Sections 5–7. The backend platform through Stage 13 (SMTP notification delivery) is implemented. Everything else in this document is **Proposed** unless a section says **Implemented**.

## System

SupplyMind v1 is a modular monolith:

- One FastAPI backend in `backend/`
- One Next.js frontend in `frontend/` (**Implemented:** landing + auth shells + API client; product screens pending)
- One PostgreSQL 16 database
- One worker process, later, from the same backend codebase, using a `jobs` table and `SELECT … FOR UPDATE SKIP LOCKED`

Not in v1: Redis, Celery, another message broker, microservices, Kubernetes, a customer-facing public API, automated purchasing, and a language model that calculates risk.

```text
Browser (Next.js in frontend/)
    |  HTTPS, cookie session, CSRF header on mutations
    v
FastAPI  /api/v1          Implemented: process, config, probes, error envelope,
    |                               identity, sessions, CSRF, current workspace,
    |                               vendors, products, primary/backup links,
    |                               stock adjustments and stock summary,
    |                               onboarding and company profile,
    |                               sales CSV import,
    |                               orders, receipts, delivery performance,
    |                               causal risk snapshots and recalculation,
    |                               seasonality/FX signals, alert lifecycle,
    |                               OpenAI explanation layer + deterministic fallback,
    |                               SMTP notification delivery + recipient verification
    |                     Frontend: landing + auth wired; product screens pending
    v
PostgreSQL 16             Implemented: schema, append-only triggers,
    |                               Stage 4–7 ledger/order/job migrations,
    |                               Stage 9 seasonality seed, Stage 11 alert columns,
    |                               Stage 13 notification_recipients
    ^
Worker (Implemented) -----+---- OpenAI (optional, unverified live); FX CBN optional;
    jobs FOR UPDATE SKIP LOCKED     SMTP via aiosmtplib (Mailpit locally)
```

Tenancy is enforced in the application: a `TenantContext`, repositories that require it, composite foreign keys `(workspace_id, parent_id)`, and tests that try cross-workspace references. PostgreSQL row-level security is a future option and is not built.

The workspace id used for authorisation comes from the server session, not from a body or URL field. That path is **Implemented** for the current user, workspace settings, onboarding, vendors, products, product–vendor links, stock adjustments, stock summary, sales imports, orders, receipts, vendor delivery performance, risk snapshots, FX status/manual/refresh, alerts, and explanations. Resource ids for later tenant data will be loaded through tenant-scoped repositories so another workspace's id is a 404. The schema rules that make cross-workspace foreign keys fail are **Implemented** and covered by database tests. PostgreSQL row-level security is still not enabled.

## Backend layout

**Implemented**

- `backend/src/supplymind/main.py` — application factory, probes, error envelope, request id, security headers, CORS
- `config.py` — typed settings
- `clock.py` — injectable clock
- `db/` — engine, session, metadata, model registry
- `core/` — password hashing, token hashing, CSRF compare, IP HMAC, tenancy type, errors, JSON logs, in-process rate limiter, pagination, ids
- `modules/*/models.py` — Section 8 tables
- `migrations/` — `0001`–`0007` (jobs, seasonality seed, alerts, notification recipients)
- `modules/identity/` and `modules/workspaces/` — registration, sessions, CSRF, current workspace, notification prefs, recipient verification routes
- `modules/catalog/` — vendors, products, primary/backup links, soft archive; create initializes opening stock via inventory
- `modules/inventory/` — append-only stock adjustments, product stock summary, `FOR UPDATE` balance updates
- `modules/onboarding/` — guided company → vendors → products → sales → risk factors → finish
- `modules/workspaces/` — company profile fields and enabled risk-factor settings
- `modules/sales/` — CSV upload/preview staging, commit to sales_daily/coverage, optional stock deduction
- `modules/orders/` — vendor orders, partial/full receipts, cancel, delivery-performance observations
- `modules/jobs/` — enqueue/claim/retry, allowlisted handlers, worker loop; `python -m supplymind.worker`
- `modules/risk/` — causal demand/arrival/probability engine, snapshots, recalculation API and jobs
- `modules/signals/` — seasonality dataset + FX providers (manual / CBN NFEM)
- `modules/alerts/` — lifecycle sync from risk, acknowledge/resolve API, hysteresis and escalation
- `modules/notifications/` — SMTP provider, templates, delivery job, cooldown, recipient verification
- `modules/explanations/` — request builder, OpenAI provider, validation, fallback, usage metering, job + API
- `modules/audit/` — append-only writes plus tenant-scoped `GET /api/v1/audit-logs` (pagination, allowlisted filters)
- `modules/explanations/` — also exposes `GET /api/v1/ai-usage` from existing metering
- `backend/tests/` — unit tests, PostgreSQL schema/migration tests, identity through Stage 14 isolation

**Not started:** frontend screens. See `docs/NOTIFICATIONS.md`.

Routers validate and authorise. Services hold business rules and take a `Clock`. Workspace repositories are the code that reads tenant rows, and they require `TenantContext`. Account tables are not tenant tables (D-017). Business code does not call `datetime.now()`.

## API conventions (Proposed, from Section 7)

- JSON under `/api/v1`, except CSV upload which will be multipart
- Page envelope `{items, page, page_size, total}` with `page_size` at most 100
- Errors `{error: {code, message, details?, request_id}}`
- Mutating cookie-authenticated requests require the CSRF header (D-017). Register, login, and password reset are the documented exceptions.
- Idempotency for import commit, job enqueue, and alert creation will follow Sections 7 and 10.7. Section 14's further idempotency text is missing and is not guessed.

`GET /health` and `GET /ready` are probes outside `/api/v1` (D-013).

## Data

Tenant tables carry `workspace_id`. Child rows reference parents with composite foreign keys. Money and quantities use the numeric types in D-005. Timestamps are `timestamptz` in UTC. Business dates are `date`. Products and vendors use `archived_at` rather than hard deletes.

`stock_adjustments` and `audit_log` are append-only at the database for `UPDATE` and `DELETE`. Product create and stock adjustments keep `products.current_stock` aligned with the latest committed ledger `balance_after` (D-019).

The risk engine, when built, stays behind `modules/risk`. A language-model adapter may only explain a stored snapshot. Numbers in the UI will be read from the snapshot, not from model prose.

## Configuration and environments

`APP_ENV` is `development`, `test`, or `production`. Provider selection will be configuration, not scattered `if APP_ENV` checks in business code.

- `development` — Compose PostgreSQL and Mailpit (`deploy/dev/compose.yml`)
- `test` — ephemeral PostgreSQL; external services mocked. Live calls are out of the default test run.
- `production` — **Proposed:** one Compose stack behind Caddy, with backups. Not written and not deployed.

Secrets have no code defaults. See `.env.example` and D-010.

## Logging

**Implemented:** JSON logs with `request_id`, without query strings. Access logs include non-negative `duration_ms` (monotonic clock), `http_status`, method, and path only. Unhandled errors return a generic message and no stack trace. Readiness failures do not return the driver exception text.

## API contract (Stage 15 — Implemented)

- Source of truth: FastAPI app + `supplymind.api.openapi` customization (cookie/CSRF/ops security, `Retry-After`, Decimal-as-string schemas).
- Frozen artifact: `docs/openapi.json` via `scripts/export_openapi.py`.
- Generated TypeScript: `frontend/src/api/schema.d.ts` via `openapi-typescript`.
- CI drift: `scripts/check_openapi_drift.py` and `frontend` `npm run check:api` (D-035–D-039).

## Frontend (D-040 — Next.js App Router)

**Implemented:** Next.js App Router under `frontend/src/app`, marketing landing, `/sign-in` and `/sign-up` against `/api/v1/auth/*`, demo workspace UI under `/app/*` (overview, inventory, product detail, risk, alerts, suppliers — labelled sample data, not session-gated), central `src/lib/api` client with cookie credentials and CSRF, Stage 15 `src/api/schema.d.ts` + `generate:api` / `check:api`. Competing `newfrontend/` and `supplymind-with-dashboard/` trees were consolidated and removed (D-040).

**Pending:** Session protection for `/app`, live API wiring for inventory/risk/alerts/suppliers, onboarding wizard, sales/orders, AI explanations UI, reports/settings. Numbers remain backend-authored; the UI must not recalculate risk.

See `frontend/README.md` and D-040.

## Worker (Implemented)

The `jobs` table is claimed with `FOR UPDATE SKIP LOCKED`. Start with `python -m supplymind.worker` (or `supplymind-worker`). See D-024. Registered business types include `risk.recalculate_product`, `fx.refresh`, `explanation.generate`, and `notification.deliver`.

**Ops visibility:** Token-gated `GET /ops/jobs` returns status counts, per-type counts, failed/retry-exhausted/abandoned aggregates, and safe notification delivery aggregates (D-033).

**Worker liveness limitation:** `/health` is API-process liveness only. `/ready` checks database connectivity only. Neither proves the background worker is processing jobs. Detect a stopped or stuck worker via `/ops/jobs` (`pending`, `abandoned_running`, failed types), worker logs, and stale job locks. No worker heartbeat was added in Stage 14 (D-033).

## Deployment (not started)

Do not treat `deploy/prod/README.md` as a deployment. Production hosting in the master prompt is one small VPS, Caddy, containerised PostgreSQL, and `pg_dump` to S3-compatible storage. None of that has been provisioned.
