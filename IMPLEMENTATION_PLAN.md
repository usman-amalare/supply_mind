# Implementation plan

This ledger is **reconstructed**. Master-prompt Sections 14–16 and Appendix A are not in the repository copy. See `docs/DECISIONS.md` D-001. Do not treat a stage as complete until its acceptance checks have been run and recorded here.

Status words: **Implemented**, **Measured**, **Proposed**, **Assumed**, **Blocked**, **Not started**.

## Repository inspection (Measured)

Commands run on 2026-10-29 from the repository root:

- `git status --short` and `git log -5 --oneline`
  - Tracked file: `readme.Md` only (commits `3639167` Create readme.Md, `723b37d` removed licence from readme to test).
  - Untracked at inspection: `SUPPLYMIND_MASTER_BUILD_PROMPT.md`, `SupplyMind — Product Brief (v1 Scope).pdf`.
- `python --version` → Python 3.12.10
- `uv --version` → uv 0.11.32
- `docker --version` → Docker version 29.6.2; `docker compose version` → v5.3.1
- `docker info` at first check failed: the Docker Desktop engine pipe was not running. `com.docker.service` was Stopped. Docker Desktop was then launched. The schema-test result below records whether the engine became usable.
- `make` → not installed (D-012)
- `node --version` → v24.18.0; `npm --version` → 12.0.2
- `python -c` check → `uuid.uuid7` is absent (D-004)
- Master prompt file ends at Section 13.2. Product brief PDF is 5 pages and was read in full.

Preserved: `readme.Md`, the master prompt, and the product brief. No application code existed before this foundation.

## Stage 0 — Repository foundation

**Status:** Implemented as documentation and directory layout. This stage does not produce a running product.

**Objective:** agent rules, ledger, architecture, decisions, root config, and the directory skeleton.

**Prerequisites:** none.

**Acceptance:**

- `AGENTS.md` exists and states the authorities, the missing sections, and the conduct rules.
- `docs/DECISIONS.md` records the prompt/brief conflicts and the missing sections.
- `backend/`, `frontend/`, `docs/`, `scripts/`, `deploy/`, `e2e/`, and `.github/workflows/` exist.
- Root `Makefile`, `.env.example`, and `.gitignore` exist.
- The master prompt and product brief are unchanged.
- Frontend screens are not started.

**Files:** `AGENTS.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `docs/DECISIONS.md`, `Makefile`, `.env.example`, `.gitignore`, `.github/workflows/ci.yml`, `readme.Md` (status section only), `frontend/README.md`, `e2e/README.md`, `scripts/README.md`, `deploy/dev/compose.yml`, `deploy/test/compose.yml`, `deploy/prod/README.md`.

## Stage 1 — Backend platform

**Status:** Implemented. The checks in the command log below passed on 2026-10-29. This is not a business-feature API. Identity, inventory operations, risk math, providers, the worker, and the frontend are **Not started**.

**Objective:** Python 3.12 project, typed settings, database engine, application factory, Section 8 models, Alembic revision, test harness, and core security primitives.

**Prerequisites:** Stage 0.

**Out of scope for this stage:** signup/login, business endpoints, CSV parsing, risk math, provider calls, worker loop, frontend, deployment.

**Acceptance:**

- `uv lock` and `uv sync` succeed.
- `ruff check`, `ruff format --check`, `mypy`, `pytest`, `bandit`, and `pip-audit` exit 0. Record each command's result.
- Against PostgreSQL 16, `alembic upgrade head` and `downgrade base` succeed.
- After upgrade, model metadata matches the database.
- The database rejects a cross-workspace composite foreign key, a case-variant duplicate SKU, a case-variant duplicate email, a delivered order without a delivery date, a second open alert with the same dedupe key, and `UPDATE`/`DELETE` on `stock_adjustments` and `audit_log`.
- `GET /health` returns 200 and the security headers. Production settings reject placeholder secrets and the example database password.
- OpenAI model id and token prices have no code defaults.

**Not acceptance of this stage:** a working onboarding flow, a calculated risk, or a live email/FX/OpenAI integration.

## Stage 2 — Identity, sessions, CSRF, and workspace context

**Status:** Implemented. **Date:** 2026-10-29.

Registration creates a user, an `Africa/Lagos` / `NGN` workspace, an owner membership, workspace settings, and a server session in one transaction. Login, logout, session rotation, idle and absolute timeouts, and revoke-all are enforced. Session and CSRF secrets are stored as SHA-256 hashes. Cookie-authenticated unsafe routes require the CSRF header, with the four unauthenticated exceptions in D-017. The workspace id comes from the session membership. No new migration was added.

**Evidence:** `docs/API.md`, `docs/SECURITY.md`, D-017, and the command log below. Before these changes, `uv run pytest` was **41 passed**. After them, the same command was **74 passed**, including the Stage 1 schema tests.

**Not acceptance of this stage:** email delivery of password-reset tokens, email verification, catalog data, or the Section 9 isolation suite for resources that do not have routes yet. Application-layer tenancy is not row-level security.

## Stage 3 — Vendors, products, primary/backup links, and archive

**Status:** Implemented. **Date:** 2026-10-29.

Vendors and products support create, read, list (paginated), update, and soft archive. SKU uniqueness is case-insensitive per workspace. Product PATCH cannot change `current_stock`; create may set an opening balance. Primary and backup vendors are assigned under `/api/v1/products/{id}/vendors/{role}`. Archiving a vendor that is still linked to an active product returns `409`. Catalog mutations append audit rows. No migration was added in Stage 3. Opening-stock ledger rows are Stage 4 (D-019).

**Evidence:** `docs/API.md`, D-018, and the Stage 3 command log. Before these changes, `uv run pytest` was **74 passed**. After them, **95 passed**, including Stage 1 schema and Stage 2 identity tests.

**Not acceptance of this stage (historical):** stock adjustments, orders, sales import, restore-from-archive, or isolation for routes that do not exist yet. Stock adjustments are Stage 4.

## Stage 4 — Append-only stock adjustments and ledger balance

**Status:** Implemented. **Date:** 2026-10-29.

Product create always writes one `initial` ledger row with the opening quantity in the same transaction. Migration `0002_stock_ledger_baseline` backfills a labelled baseline for products that had stock without ledger rows, without changing quantities. `POST /api/v1/products/{id}/stock-adjustments` locks the product, updates `current_stock`, appends one ledger row, and audits in one transaction. Negative resulting stock is rejected (`insufficient_stock`). Concurrent deductions are serialized with `FOR UPDATE`. Ledger `UPDATE`/`DELETE` remain blocked by Stage 1 triggers. History and stock-summary read APIs are tenant-scoped. See D-019.

**Evidence:** `docs/API.md`, `docs/SECURITY.md`, D-019, and the Stage 4 command log. Before these changes, `uv run pytest` was **95 passed**. After them, **113 passed**, including Stages 1–3 and inventory concurrency, append-only, migration upgrade/downgrade/re-upgrade, and isolation coverage for the new routes.

**Not acceptance of this stage:** orders, sales import, restore-from-archive, automatic repair of mismatched balances, or a general request-idempotency framework for adjustments.

## Stage 4.5 — Business onboarding and company profile

**Status:** Implemented. **Date:** 2026-12-07.

Completes the PRD onboarding gap left after Stages 2–4: company profile fields on `PATCH /workspace`, `enabled_risk_factors` on workspace settings, and `GET|POST /api/v1/onboarding[/advance]` with §4.3 step order and gates (D-020). No Alembic revision. Currency/timezone remain registration defaults on this surface. Sales CSV remains optional at the `sales_history` step until Stage 5.

**Evidence:** `docs/API.md`, D-020, and the Stage 4.5 command log. Before these changes, `uv run pytest` was **113 passed**. After them, **117 passed**.

**Not acceptance of this stage:** orders, sales CSV import, risk engine, or frontend wizard screens.

## Stage 5 — Sales history CSV import

**Status:** Implemented. **Date:** 2026-12-07.

Operator roadmap Stage 5 (sales before orders; D-021). Multipart CSV upload parses into staged rows, commit writes `sales_daily` + `sales_coverage`, optional `sale_deduction` stock updates default off. Duplicate file hash and product/date policies enforced. Dependency `python-multipart` added (D-022). No Alembic revision.

**Evidence:** `docs/API.md`, D-021, D-022, and the Stage 5 command log. Before these changes (with Stage 4.5 uncommitted in tree), `uv run pytest` baseline for the combined session was **117 passed** after 4.5 verification. After Stage 5, **123 passed**.

**Not acceptance of this stage:** orders/delivery, risk engine, non-ISO date formats, or frontend import UI.

## Stage 6 — Orders, delivery receipts, and vendor delivery performance

**Status:** Implemented. **Date:** 2026-12-07.

Records vendor orders and partial/full receipts for delivery-performance measurement (D-023). Receipts append `receipt` ledger rows and update `qty_received` in one transaction. Delivered orders require `actual_delivery_date`. Cancel only when open with zero receipts. Vendor delivery-performance exposes transparent observations; aggregates are labelled `insufficient` until ≥5 delivered orders. Migration `0003_order_line_constraints`. D-021 replace+deduct compensating ledger entries verified in the same session.

**Evidence:** `docs/API.md`, D-021 (updated), D-023, and the Stage 6 command log. Before Stage 6 in this session, `uv run pytest` was **123 passed** (Stages 0–5). After D-021 fix + Stage 6, **129 passed** (final count recorded in the command log).

**Not acceptance of this stage:** procurement workflows, receipt reversal, risk-engine use of reliability, or frontend screens.

## Stage 7 — Job queue and worker process

**Status:** Implemented. **Date:** 2026-12-07.

PostgreSQL `jobs` table remains the queue (no Redis/Celery). Worker claims with `SELECT … FOR UPDATE SKIP LOCKED`, dispatches allowlisted handlers, retries with exponential backoff, recovers abandoned locks, and shuts down gracefully. Migration `0004_jobs_worker_columns` adds `max_attempts`, `priority`, `started_at`, `completed_at`, and status `cancelled`. Enqueue is code-only (`JobService`); `GET /ops/jobs` is ops-token gated outside `/api/v1`. Built-in handler: `system.ping` only. See D-024.

**Evidence:** `docs/API.md`, D-024, and the Stage 7 command log. Before Stage 7, `uv run pytest` was **129 passed**. After Stage 7, count recorded in the command log.

**Not acceptance of this stage:** risk/FX/email/explanation jobs, Super Admin UI, or a distributed scheduler beyond in-worker polling.

## Stage 8 — Deterministic baseline risk engine

**Status:** Implemented. **Date:** 2026-12-09. **Commit:** `652b0ed` (includes Stages 4.5–8).

`docs/RISK_ENGINE.md` documented Section 10 demand, arrival, stock-out probability, confidence, and bands. Engine version was `baseline-1.0.0` (superseded by Stage 9 `causal-1.0.0`). See D-025.

**Evidence:** Stage 8 quality gates — `167 passed, 2 warnings`; ruff/mypy/bandit/pip-audit exit 0 (2026-12-10).

## Stage 9 — Seasonality, FX, and causal Shapley

**Status:** Implemented. **Date:** 2026-12-10.

Combines reconstructed plan Stages 9–10 per the Stage 9 execution brief (D-026). Nigerian seasonality dataset with cited dates; live FX evaluation (CBN NFEM + ExchangeRate-API); `FxRateProvider` with manual + `cbn_nfem`; causal exact Shapley; migration `0005` seeds events. `dowhy`/`pgmpy` not added. Docs: `RISK_ENGINE.md`, `FX_PROVIDER_EVALUATION.md`, `KNOWN_LIMITATIONS.md`, D-026.

**Not acceptance of this stage:** alert lifecycle, explanations, email, backtest accuracy claims, or the brief’s unattended FX criterion while default provider is manual.

## Stage 11 — Alert lifecycle

**Status:** Implemented. **Date:** 2026-12-10.

Alert open/ack/resolve/auto-resolve; stock-out from medium+ bands; reorder-point alerts; hysteresis on triggering band; multi-step escalation notifications with `event_key`; per-product opened cooldown (critical open bypass); risk sync on new and reused snapshots; migration `0006`; API + isolation tests. Notification rows are `pending_delivery` only — **no SMTP** (Stage 13). Decisions: D-027.

## Stage 12 — External OpenAI explanation layer

**Status:** Implemented (live OpenAI **UNVERIFIED**). **Date:** 2026-12-10.

§12.2 request builder from persisted snapshots; §12.4 validation; deterministic fallback; official `openai` SDK adapter; cache via `explanations` unique key; `explanation.generate` job; usage metering/`blocked_requests` when caps configured; API generate/get routes; isolation tests. Docs: `docs/EXPLANATIONS.md`, D-028. Default without key/model/prices/caps is fallback only (D-008 unresolved).

## Stage 13 — SMTP email notification delivery

**Status:** Implemented (live Mailpit/production SMTP **UNVERIFIED** in CI). **Date:** 2026-12-10.

`EmailProvider` + `aiosmtplib` SMTP; delivery states; `notification.deliver` jobs; send-time 24h per-product cooldown with critical bypass; `notification_recipients` verification (migration `0007`); password-reset mail; templates; Mailpit docs. Decisions: D-029. Docs: `docs/NOTIFICATIONS.md`.

## Stage 14 — Security, auditability, and operational monitoring

**Status:** Implemented with documented limitations. **Date:** 2026-12-10.

Explanation generate rate limits + `Retry-After`; durable `ai_cap_blocked` and FX mutation audit events; `GET /api/v1/audit-logs` and `GET /api/v1/ai-usage` with isolation tests; access-log `duration_ms`; richer token-gated `/ops/jobs` aggregates; proxy/single-process limiter and worker-liveness documentation. Decisions: D-030–D-034. **No migration** (head remains `0007_notification_recipients`). Worker heartbeat **not** implemented (D-033). Live OpenAI/SMTP still unverified.

## Stage 15 — OpenAPI contract freeze and TypeScript contracts

**Status:** Implemented. **Date:** 2026-12-10.

Custom OpenAPI metadata (session cookie, CSRF header, ops token, `Retry-After`, Decimal-as-string schemas); frozen `docs/openapi.json`; `openapi-typescript` → `frontend/src/api/schema.d.ts`; CI drift for OpenAPI and TS; human API docs updated. Decisions: D-035–D-039. **No migration.** No frontend screens (Stage 16). No Caddy (Stage 18).

## Later stages (Proposed, reconstructed)

Do not start a stage until the previous one's acceptance criteria are recorded as passed.

| Stage | Objective | Prerequisites |
|---|---|---|
| 10 | *(Folded into Stage 9 — causal Shapley shipped as D-026. Reserved if further DAG tooling is justified.)* | — |
| 11 | Alert lifecycle, dedupe, hysteresis, cooldown | **Done** |
| 12 | Explanation provider, fallback, validation, cache, caps | **Done** (live model still unverified) |
| 13 | Email notifications over SMTP. Mailpit locally. Delivery without credentials is a tested failure, not a fake send | **Done** (live SMTP unverified) |
| 14 | Monitoring, audit completeness, rate limits on the expensive routes, bandit and pip-audit gate | **Done** (see Stage 14 section; worker heartbeat deferred) |
| 15 | OpenAPI freeze for the built routes and generated TypeScript types | **Done** |
| 16 | Frontend application, after those contracts | Stage 15 for the screens being built |
| 17 | Playwright onboarding-to-alert path | Stages 15 and 16, plus the backend path under test |
| 18 | Deployment assets (Caddy, backup, restore). Writing them is not deploying them | Stage 1 at minimum; production cutover is a separate explicit action |
| 19 | Acceptance report against the brief's definition of done, including unmet pilot and unverified FX items | Evidence from earlier stages |

Each feature stage's acceptance is: the behaviour specified for it in Sections 7–13 or the product brief, tests for the happy path and the stated failure and tenancy cases, and commands recorded in this file. A stage that calls a third party is not accepted as a live integration unless a live call was made and recorded.

The product brief's pilot (3–5 businesses for 4 weeks) and the "Naira rate updates without manual work" criterion stay open. They are not implied by unit tests.

## Known gaps

- Sections 14–16 and Appendix A are missing (D-001).
- GNU make is not installed locally (D-012).
- No agreed AI monthly cap (D-008).
- FX default remains `manual`; `cbn_nfem` is optional after live verification (D-026). Brief unattended-update criterion still unmet on default.
- Some lunar 2027–2028 and national 2028 school rows remain `needs_verification`.
- Password-reset and alert email require `SMTP_ENABLED` and verified recipients; live SMTP outside mocked tests is unverified (D-029).
- Vendor and product restore-from-archive is not implemented.
- Stock `source_ref` is not an idempotency key; only one `initial` per product is enforced (D-019).
- Detected ledger `mismatch` is reported, not auto-repaired.
- Workspace currency/timezone are not editable via the company-profile API (D-020).
- Sales import `replace` without `deduct_from_stock` does not reverse a prior stock deduction (D-021).
- Order receipt reversal / editing delivered history is not implemented (D-023).
- Auth and explanation rate limits are in-process only and use the socket address, not a forwarded client IP (D-030, D-034).
- Worker liveness is not probed by `/health` or `/ready` (D-033).
- `TRUNCATE` on append-only tables is not blocked (D-011).

## Stage 16 — Frontend foundation / product integration (in progress)

**Status:** Partial — API-wired workspace screens + Gemini adapter. **Date:** 2026-12-10.

Next.js App Router (D-040). Stage 15 contracts preserved. **16B1:** cookie session + CSRF. Subsequent work: typed API service modules; onboarding wizard; live Overview / inventory / products / suppliers / sales / orders / risk / alerts / insights / settings; `/admin` documents missing platform APIs (no fake admin). Demo identity removed from live screens. Reports API still **MISSING**. Platform admin role/APIs still **MISSING**.

**D-041:** `AI_PROVIDER=openai|gemini` with `GeminiExplanationProvider` (`google-genai`). OpenAI retained. Live Gemini connectivity **UNVERIFIED** without configured key/model smoke test.

**D-042:** Platform administration — `users.is_platform_admin`, workspace suspension, `/api/v1/platform-admin/*`, `/admin/*` AdminGate (not WorkspaceGate). Ops token remains server-only. Migration `0008_platform_admin`. Provision via `python -m supplymind.cli.grant_platform_admin`.

## Stage 16B — Platform-admin dashboard visual redesign

**Status:** Implemented (visual parity vs the reference screenshots **UNVERIFIED**). **Date:** 2026-12-11.

Redesigns the existing `/admin/*` surface (D-042) to the Omnipure-derived design system in `design_guide.md`. **Frontend-only. No backend, OpenAPI, or Alembic change.** Decision: D-043.

- Design tokens, Mulish/Inter/mono typography, layered soft shadows, and reduced-motion animations added to `frontend/src/app/globals.css` (`@theme`, `.admin-scope`); fonts imported in `frontend/src/app/layout.tsx`.
- Shell (`AdminShell.tsx`): light sidebar with grouped nav (OVERVIEW / PLATFORM / MONITORING / SECURITY / CONFIGURATION), solid-primary active pill, sticky header with breadcrumb + admin menu, responsive collapsed/mobile drawer.
- 9 admin pages + Workspace/User detail pages reworked: Overview, Workspaces (+`[id]`), Users (+`[id]`), AI Usage, Background Jobs, System Health, Audit Logs, Settings.
- Reusable components: `StatusBadge`, `SectionCard`, `AdminPageHeader`, `MetricCard`, `TableCard`, `Modal`, plus `feedback.tsx`, `controls.tsx`, `panels.tsx`, `charts.tsx`, and `src/lib/cx.ts`. No new dependency.
- Honest states preserved: missing endpoints render an explicit unavailable panel; unmeasured values are labelled. No demo/synthetic data introduced.

**Reference gap:** `design_guide.md` was inspected; the Omnipure dashboard screenshots were **not found in the workspace** (only library image assets exist). The primary visual acceptance target could not be compared directly (D-043).

**Not acceptance of this stage:** a pixel-match against the absent screenshots; any backend/API change; redesign of the business workspace (`/app/*`).

### Measured 2026-12-11 — Stage 16B (admin visual redesign)

Commands from `frontend/` unless noted. Live stack: Docker Postgres + Mailpit, API on `:8000`, dev web on `:3000`. `git` branch `main`, HEAD `2dfbffe`, nothing committed.

- `npm run typecheck` — exit 0.
- `npm test -- --run` — exit 0. **11 passed** (`src/lib/api/client.test.ts`).
- `npm run check:api` — exit 0 (`TypeScript API contract matches docs/openapi.json`).
- `npm run build` — exit 0 (Next.js 16.5.1, **24 routes** incl. all `/admin/*`).
- `npm run lint` — alias of `tsc --noEmit`; no ESLint configured (unchanged).
- `$env:E2E_BASE_URL="http://127.0.0.1:3000"; npx playwright test e2e/public-routes.spec.ts` — **1 failed / 3 passed**. The single failure is `public-routes.spec.ts:16` (`unauthenticated /app does not show workspace shell`), which asserts the **offline-only** "session check failed" card. With the API reachable, `/app` correctly redirects unauthenticated users to `/sign-in` (documented in the spec's own comment). Environment-dependent, pre-existing, and unrelated to `/admin`. Confirmed against the production build (`next start`, port 3100): `/app` → `/sign-in`.
- Browser inspection via Playwright (real DOM, authenticated platform admin): desktop 1440, tablet 834, mobile 390; all 9 admin pages + Workspace/User detail captured and compared against the spoken design direction. Heading audit: exactly one `h1` per page. No page/console errors during authenticated browsing.

## Next valid stage

Full pytest + frontend E2E against live stack; optional live Gemini smoke; reports API still missing. Keep regenerating OpenAPI + `schema.d.ts` when backend routes change. If the Omnipure screenshots become available, complete the pending screenshot-parity pass (D-043).

## Command log

Inspection commands are in the first section. Backend commands below were run from `backend/` unless noted. GNU `make` is not installed, so `make check` was not run. The commands `make check` would invoke were run directly.

### Measured 2026-10-29

- `uv sync --all-groups` — exit 0. Resolved 82 packages. Wrote `backend/uv.lock` and `backend/.venv`.
- `uv run ruff check src tests migrations` — exit 0 (`All checks passed`).
- `uv run ruff format --check src tests migrations` — exit 0 (64 files already formatted).
- `uv run mypy` — exit 0 (`Success: no issues found in 50 source files`).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0. No issues identified. 1609 lines of code scanned.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`. The local project `supplymind` is not on PyPI and was skipped by the auditor.
- `uv run pytest` — exit 0. **41 passed**, 1 warning, 11.05s on the final run. An earlier run spent about 164s pulling PostgreSQL 16 and starting Testcontainers. The final run reused that image.
- From the repository root: `docker compose -f deploy/dev/compose.yml config --quiet` and the same for `deploy/test/compose.yml` — exit 0. This validates Compose syntax. It does not start containers or prove the Mailpit tag can be pulled.
- Docker Desktop was started during this session. `docker info` then reported server version 29.6.2.
- `docker manifest inspect axllent/mailpit:v1.21` — exit 0. The tag exists. The image was not pulled and Mailpit was not started.

Schema tests, against PostgreSQL 16:

- Alembic upgrade to `0001_initial_schema`, downgrade to `base`, and upgrade again.
- Reflected metadata matched the SQLAlchemy models (`compare_metadata` diff empty).
- The database rejected a cross-workspace product/vendor link, a case-variant duplicate SKU, a case-variant duplicate email, a delivered order without a delivery date, an unknown order status, a second open alert with the same dedupe key, `UPDATE` on `stock_adjustments`, and `DELETE` on `audit_log`.

Warning that did not fail the run: Starlette reports that `TestClient` on the installed `httpx` is deprecated in favour of a package it calls `httpx2`. No extra package was added for that warning.

`make check`, a pulled Mailpit image, a live OpenAI call, and a live FX call were not run.

### Measured 2026-10-29 — Stage 2

Commands were run from `backend/` unless noted. GNU `make` is still not installed.

- Before identity changes: `uv run pytest` — exit 0. **41 passed**, 1 warning, 18.82s.
- `uv run ruff check src tests migrations` — exit 0 (`All checks passed`).
- `uv run ruff format --check src tests migrations` — exit 0 (81 files already formatted).
- `uv run mypy` — exit 0 (`Success: no issues found in 64 source files`).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0. No issues identified. 2910 lines of code scanned.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`. The local project `supplymind` is not on PyPI and was skipped.
- `uv run pytest` — exit 0. **74 passed**, 1 warning, 16.45s. This includes `test_migrated_schema_matches_models` and `test_migration_downgrade_and_upgrade` against PostgreSQL 16. No Alembic revision was added. `0001_initial_schema` was not edited. Alembic was not run as a separate CLI outside pytest.
- From the repository root: `docker compose -f deploy/dev/compose.yml config --quiet` and the same for `deploy/test/compose.yml` — exit 0.
- `make --version` — failed. PowerShell reported `make` is not recognized. `make check` was not run.

The same Starlette `TestClient` / `httpx` deprecation warning remains. No package was added for it. No dependency was added; `uv.lock` was not changed.

An intermediate identity pytest run failed 5 tests because a second registration in the same client sent the first session cookie and revoked it. The tests were corrected. The 74-passed run is the one above.

### Measured 2026-10-29 — Stage 3

Commands were run from `backend/` unless noted. GNU `make` is still not installed.

- Before catalog changes: `uv run pytest` — exit 0. **74 passed**, 1 warning, 24.74s.
- `uv run ruff check src tests migrations` — exit 0 (`All checks passed`).
- `uv run ruff format --check src tests migrations` — exit 0 (88 files already formatted).
- `uv run mypy` — exit 0 (`Success: no issues found in 69 source files`).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0. No issues identified. 3864 lines of code scanned.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`. The local project `supplymind` is not on PyPI and was skipped.
- `uv run pytest` — exit 0. **95 passed**, 1 warning, 21.49s. Includes Stage 1 schema upgrade/downgrade/re-upgrade and Stage 2 identity tests. No Alembic revision was added. `0001_initial_schema` was not edited.
- From the repository root: `docker compose -f deploy/dev/compose.yml config --quiet` and the same for `deploy/test/compose.yml` — exit 0.

The Starlette `TestClient` / `httpx` deprecation warning remains. No dependency was added; `uv.lock` was not changed.

### Measured 2026-10-29 — Stage 4

Commands were run from `backend/` unless noted. GNU `make` is still not installed.

- Before stock-ledger changes in this verification pass: Stage 3 baseline was **95 passed**.
- `uv run ruff check src tests migrations` — exit 0 (`All checks passed`).
- `uv run ruff format --check src tests migrations` — exit 0 (94 files already formatted).
- `uv run mypy` — exit 0 (`Success: no issues found in 73 source files`).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0. No issues identified. 4331 lines of code scanned.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`. The local project `supplymind` is not on PyPI and was skipped.
- `uv run pytest` — exit 0. **113 passed**, 1 warning, 26.14s. Includes Stage 1 schema tests, Stage 2 identity, Stage 3 catalog, inventory concurrency / append-only / rollback, and `0002_stock_ledger_baseline` upgrade/downgrade/re-upgrade. `0001_initial_schema` was not edited.
- From the repository root: `docker compose -f deploy/dev/compose.yml config --quiet` and the same for `deploy/test/compose.yml` — exit 0.

The Starlette `TestClient` / `httpx` deprecation warning remains. No dependency was added for Stage 4.

### Measured 2026-12-07 — Stage 4.5 (onboarding)

Commands were run from `backend/` unless noted. Docker Desktop was started in this session after `com.docker.service` was Stopped; integration tests then used Testcontainers PostgreSQL 16.

- Before onboarding changes: `uv run pytest` — exit 0. **113 passed**, 1 warning, 30.43s.
- `uv run ruff check src tests migrations` — exit 0.
- `uv run ruff format --check src tests migrations` — exit 0 (98 files already formatted).
- `uv run mypy` — exit 0 (`Success: no issues found in 76 source files`).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0.
- `uv run pip-audit` — exit 1. Reported known vulnerabilities in transitive packages `filelock` 4.2.4 and `opentelemetry-api` 1.45.1 (via Testcontainers/dev tooling). Not upgraded in this stage; recorded as an outstanding dependency finding.
- `uv run pytest` — exit 0. **117 passed**, 1 warning, 28.20s. No Alembic revision was added. `0001` / `0002` were not edited.

### Measured 2026-12-07 — Stage 5 (sales import)

Commands were run from `backend/`. Stage 4.5 remained uncommitted in the working tree and was re-verified first (`test_onboarding` + auth route guard: **7 passed**).

- `uv add python-multipart` — exit 0. Locked `python-multipart==0.0.34` (D-022).
- `uv run ruff check src tests migrations` — exit 0.
- `uv run ruff format --check src tests migrations` — exit 0.
- `uv run mypy` — exit 0 (`81` source files).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0.
- `uv run pip-audit` — exit 1. Same transitive `filelock` / `opentelemetry-api` findings as Stage 4.5.
- `uv run pytest` — exit 0. **123 passed**, 1 warning, 29.66s. No Alembic revision. Includes sales upload/commit/coverage/isolation and Stages 0–4.5.
- From the repository root: `docker compose -f deploy/dev/compose.yml config --quiet` and `deploy/test/compose.yml` — not re-run in the final sales pass; prior session exit 0.

### Measured 2026-12-07 — D-021 resolve + Stage 6 (orders)

Commands were run from `backend/` unless noted. Stage 4.5 and Stage 5 work remained uncommitted in the working tree and was re-verified.

- Baseline reproduce: prior Stage 5 suite **123 passed** (Measured earlier this session).
- D-021: `replace` + `deduct_from_stock` now appends compensating `correction` then new `sale_deduction` (append-only). Integration coverage in `test_sales_replace_deduct_reverses_prior_and_applies_new`.
- Dependency upgrades (transitive CVE remediation, not blind major bumps): `filelock` 4.2.4 → **4.3.3** (via `pip-audit` → `cachecontrol[filecache]`); `opentelemetry-api` 1.45.1 → **1.46.1** (via `fastapi`).
- `uv run ruff check src tests migrations` — exit 0.
- `uv run ruff format --check src tests migrations` — exit 0.
- `uv run mypy` — exit 0 (`85` source files after Stage 6).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`. Local package `supplymind` skipped (not on PyPI).
- From the repository root: `docker compose -f deploy/dev/compose.yml config --quiet` and `deploy/test/compose.yml` — exit 0.
- `uv run pytest` — exit 0. **129 passed**, 2 warnings, 106.11s. Includes D-021 replace+deduct ledger test, Stage 6 orders/receipts/cancel/isolation/delivery-performance (including ≥5 sufficiency), and Stages 0–5. Migration `0003_order_line_constraints` exercised via Testcontainers schema suite.

### Measured 2026-12-07 — Stage 7 (job queue and worker)

Commands were run from `backend/` unless noted. Stages 4.5–6 remained uncommitted in the working tree.

- `uv run ruff check src tests migrations` — exit 0.
- `uv run ruff format --check src tests migrations` — exit 0.
- `uv run mypy` — exit 0 (`94` source files).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`.
- From the repository root: `docker compose -f deploy/dev/compose.yml config --quiet` — exit 0.
- `uv run pytest` — exit 0. **142 passed**, 2 warnings, 109.67s. Includes job enqueue/claim/concurrency/retry/abandon/shutdown/ops-token/tenant scoping and Stages 0–6. Migration `0004_jobs_worker_columns` included in schema upgrade/downgrade coverage.

### Measured 2026-12-09 — Stage 8 (baseline risk engine)

Commands were run from `backend/` unless noted. Stages 4.5–7 remained uncommitted in the working tree. Docker Desktop was started for Testcontainers.

- `uv add numpy scipy` — exit 0 (`numpy==2.5.5`, `scipy==1.18.1`).
- `uv run ruff check src tests migrations` — exit 0.
- `uv run ruff format --check src tests migrations` — exit 0.
- `uv run mypy` — exit 0 (`108` source files).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`.
- `uv run pytest` — exit 0. **167 passed**, 2 warnings, 128.18s. Includes ≥20 hand-checked unit scenarios + independent oracle, risk API/persistence/job enqueue/isolation, and Stages 0–7. No new Alembic revision (existing `risk_snapshots` table).

### Measured 2026-12-10 — Stage 8 finalize (commit/push)

- Working tree Stages 4.5–8 verified again: pytest **167 passed**, 2 warnings; ruff/mypy/bandit/pip-audit exit 0.
- Commit `652b0ed` `feat(risk): implement baseline inventory risk engine` pushed to `origin/main` (`bac67ad..652b0ed`).

### Measured 2026-12-10 — Stage 9 (seasonality, FX, causal)

Commands from `backend/` unless noted.

- Live FX probes: CBN `GetAllNFEM_Rates` HTTP 200; `open.er-api.com/v6/latest/USD` HTTP 200; Frankfurter CBN provider HTTP 200. Recorded in `docs/FX_PROVIDER_EVALUATION.md`.
- `uv sync --all-groups` — exit 0 (`httpx` promoted to runtime dependency).
- `uv run ruff check src tests migrations` — exit 0.
- `uv run ruff format --check src tests migrations` — exit 0.
- `uv run mypy` — exit 0 (`120` source files).
- `uv run bandit -c pyproject.toml -r src` — exit 0.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`.
- `uv run pytest` — exit 0. **185 passed**, 2 warnings, 129.08s. Migration `0005_seed_seasonal_events` included.

### Measured 2026-12-10 — Stage 11 (alert lifecycle)

Commands from `backend/` unless noted.

- `uv run ruff check src tests migrations` — exit 0.
- `uv run ruff format --check src tests migrations` — exit 0.
- `uv run mypy` — exit 0 (`126` source files).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0. No issues identified.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`. Local package `supplymind` skipped (not on PyPI).
- `uv run pytest` — exit 0. **198 passed**, 2 warnings, 71.83s. Migration `0006_alert_lifecycle` included (upgrade + downgrade with multi-escalation collapse).

### Measured 2026-12-10 — Stage 12 (OpenAI explanations)

Commands from `backend/` unless noted.

- `uv add openai` — exit 0 (`openai==3.66.0`).
- `uv run ruff check src tests migrations` — exit 0.
- `uv run ruff format --check src tests migrations` — exit 0.
- `uv run mypy` — exit 0 (`137` source files).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0. No issues identified.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`. Local package `supplymind` skipped.
- `uv run pytest` — exit 0. **217 passed**, 1 warning, 58.16s. No new Alembic revision (existing `explanations` / `ai_usage` tables). Live OpenAI not called.

### Measured 2026-12-10 — Stage 13 (SMTP notifications)

Commands from `backend/` unless noted.

- `uv add aiosmtplib` — exit 0 (`aiosmtplib==5.1.3`).
- `uv run ruff check src tests migrations` — exit 0.
- `uv run ruff format --check src tests migrations` — exit 0.
- `uv run mypy` — exit 0 (`144` source files).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0. No issues identified.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`. Local package `supplymind` skipped.
- `uv run pytest` — exit 0. **243 passed**, 1 warning, 57.11s. Migration `0007_notification_recipients` included (upgrade/downgrade/`alembic check` against local Postgres 16). Live Mailpit SMTP not called in CI.

### Measured 2026-12-10 — Stage 14 (security / audit / ops)

Commands from `backend/` unless noted. GNU `make` still not installed; `make check` equivalents run directly. **No Alembic migration** (head remains `0007_notification_recipients`).

- `uv run ruff check src tests migrations` — exit 0.
- `uv run ruff format --check src tests migrations` — exit 0 (191 files).
- `uv run mypy` — exit 0 (`148` source files).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0. No issues identified. 13620 LOC scanned.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`. Local package `supplymind` skipped.
- `uv run pytest` — exit 0. **250 passed**, 1 warning, 219.39s. Live OpenAI and live SMTP not called.

### Measured 2026-12-10 — Stage 15 (OpenAPI + TypeScript contracts)

Commands from `backend/` unless noted. GNU `make` still not installed for local `make check`; equivalents and frontend npm scripts run directly. **No Alembic migration.**

- `uv run python ../scripts/export_openapi.py` — exit 0. Wrote `docs/openapi.json` (**55 paths**, **84 schemas**).
- `uv run python ../scripts/check_openapi_drift.py` — exit 0.
- `uv run ruff check src tests` / `ruff format --check` — exit 0.
- `uv run mypy` — exit 0 (`149` source files).
- `uv run bandit -c pyproject.toml -r src/supplymind` — exit 0. No issues identified.
- `uv run pip-audit` — exit 0. `No known vulnerabilities found`. Local package `supplymind` skipped.
- `uv run pytest` — exit 0. **256 passed**, 1 warning, 154.51s.
- From `frontend/`: `npm install` / `npm run generate:api` / `npm run check:api` — exit 0 (`openapi-typescript@7.10.1` → `src/api/schema.d.ts`).

### Measured 2026-12-10 — Stage 16 foundation (Next.js integration)

Commands from `frontend/` unless noted. **No backend or Alembic changes.** `newfrontend/` retained as reference until cleanup.

- `npm install` — exit 0. Resolved `next@16.5.1`, `react@19.3.1`, `lucide-react@1.89.0`, `tailwindcss@4.3.5`, `typescript@5.8.3`, `openapi-typescript@7.10.1`.
- `npm run typecheck` — exit 0.
- `npm run check:api` — exit 0 (`TypeScript API contract matches docs/openapi.json`).
- `npm run build` — exit 0 (Next.js 16.5.1). Routes: `/`, `/sign-in`, `/sign-up`, `/app`.
- `npm run lint` / `next lint` — **not configured** (no ESLint script in this package; typecheck + build are the frontend gates).

### Measured 2026-12-10 — Frontend consolidation (landing + dashboard)

Commands from `frontend/`. **No backend/OpenAPI/Alembic changes.** Sources: landing from canonical `frontend/` (design parity with `newfrontend/` / dashboard-package marketing); dashboard from `supplymind-with-dashboard/frontend`.

- `npm run typecheck` — exit 0.
- `npm run check:api` — exit 0.
- `npm run build` — exit 0. Routes: `/`, `/sign-in`, `/sign-up`, `/app`, `/app/inventory`, `/app/inventory/[sku]`, `/app/risk`, `/app/alerts`, `/app/suppliers`.
- After verification: removed redundant `newfrontend/` and `supplymind-with-dashboard/`.

### Measured 2026-12-10 — Stage 16B1 (auth / session / protected workspace)

Commands from `frontend/`. **No backend/OpenAPI/Alembic changes.** Live browser↔API auth against a running backend was **not** executed in this session.

- `npm install` — exit 0 (added `vitest@3.2.x`).
- `npm run test` — exit 0. **11 passed** (`src/lib/api/client.test.ts`).
- `npm run typecheck` — exit 0.
- `npm run check:api` — exit 0.
- `npm run build` — exit 0.

### Measured 2026-12-10 — Product integration + Gemini adapter (D-041)

Backend (`backend/`):

- `uv sync --all-groups` — exit 0 (added `google-genai`).
- `uv run ruff check src tests migrations` — exit 0.
- `uv run mypy` — exit 0 (150 source files).
- `uv run pytest tests/unit/test_config.py tests/unit/test_explanations.py -q` — exit 0. **29 passed**.
- `uv run pytest -q` — exit 0. **261 passed**, 1 warning, ~71s.
- `uv run bandit -c pyproject.toml -r src/supplymind -q` — exit 0.
- `uv run pip-audit` — exit 0 (`No known vulnerabilities found`; local `supplymind` skipped).

Frontend (`frontend/`):

- `npm run test` — exit 0. **11 passed**.
- `npm run check:api` — exit 0 (contract matches `docs/openapi.json`).
- `npm run build` — exit 0 (routes include `/app/*`, `/admin`, `/sign-in`, `/sign-up`).
- `npx playwright test e2e/public-routes.spec.ts` — exit 0. **4 passed** (public/admin/gate surfaces; no live API).
- Full workflow Playwright (`E2E_FULL=1`) and live Gemini/SMTP smoke — **NOT VERIFIED** this session.

**No Alembic migration** for Gemini (config-only). OpenAPI unchanged. Dirty tree left uncommitted (mixed Stage 16 + Gemini work).

