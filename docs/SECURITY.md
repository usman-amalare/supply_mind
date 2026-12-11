# Security

This file records the controls that are implemented and the limits that are not. It is not a claim that the product has finished Section 9.

## Authentication

Passwords are hashed with Argon2id through `argon2-cffi`. Parameters come from `ARGON2_TIME_COST`, `ARGON2_MEMORY_COST`, and `ARGON2_PARALLELISM`. Defaults are the library's RFC 9106 low-memory profile (time 3, 64 MiB, parallelism 4). There is no custom hash and no breach-list lookup.

The minimum length is 10 characters, from the master prompt. The maximum is 128 so a request cannot submit an unbounded password. Stored hashes and raw session tokens are not returned and are not written to logs.

Login uses one error for unknown accounts, wrong passwords, inactive users, and unusable password hashes. Unknown and inactive lookups pay for a dummy Argon2 verification. A corrupt hash returns the same error and does not raise.

## Sessions

Sessions live in PostgreSQL. The cookie value and the CSRF value are stored only as SHA-256 hashes. Logout revokes the current row. Revoke-all sets `revoked_at` on every active row for that user before the handler returns success.

Expired, revoked, missing, and malformed cookies are rejected. Idle and absolute timeouts are the settings in `.env.example`. Tests move an injected clock instead of sleeping.

Production cookies are `Secure`. Development and test may set `SESSION_COOKIE_SECURE=false` for HTTP. Production startup rejects that.

## CSRF and CORS

Mutating cookie-authenticated `/api/v1` routes require `X-CSRF-Token` (or the configured header name). The comparison uses the hash stored on that session. A token from another session does not work. Calling `GET /api/v1/auth/csrf` replaces the current token.

Register, login, and the two password-reset posts do not require a CSRF header. They are the routes that create or recover a credential. A cross-site login that causes the browser to store a new cookie is a residual risk of that exception; `SameSite=Lax` blocks the cookie from being sent on a cross-site POST.

CORS allows only origins listed in `FRONTEND_ORIGINS`, with credentials. `*` is rejected at startup.

## Platform administration (D-042)

Platform administrators are distinct from workspace owners. Privilege is `users.is_platform_admin`, granted only via the operator CLI (`python -m supplymind.cli.grant_platform_admin`), never via public registration. Routes under `/api/v1/platform-admin/*` use `PlatformAdminContext` (session cookie + flag) and `require_platform_csrf`. Workspace membership is not consulted for these routes. `/ops/jobs` and `OPS_TOKEN` / `X-Ops-Token` must not appear in browser code or frontend env. Suspended workspaces (`workspaces.suspended_at`) are refused by `get_auth_context` with `workspace_suspended`; platform-admin routes remain available. Responses never include password hashes, session secrets, AI keys, SMTP passwords, or the ops token.

## Tenancy

A workspace is the tenant. The id is loaded from the authenticated user's owner membership. It is not taken from a body, query, header, or path.

`WorkspaceRepository` refuses to construct without a `TenantContext` and queries only that workspace. Users, sessions, and password-reset tokens are account records, not tenant records. Creating the first workspace cannot take a tenant id that does not exist yet; that insert does not accept a client id.

A user with no membership, or with more than one, is denied. Settings for the caller's workspace are the only settings these routes can read or change. This is application-layer tenancy. PostgreSQL row-level security is not enabled.

Catalog vendors, products, and product–vendor links are isolated in Stage 3. Stock adjustments and product stock summaries are isolated in Stage 4. Onboarding status and advance are isolated to the session workspace (D-020). Sales imports and product sales reads are isolated in Stage 5 (D-021). Foreign ids return `404`. List endpoints never mix workspaces. Soft archive keeps rows; archived SKUs stay reserved by the case-insensitive unique index. Adjustments on archived products are refused with the same `404`.

Section 9 also requires an isolation test for every later resource type. Orders, risk snapshots, alerts, explanations, notification-recipient verification, audit-log reads, and AI-usage reads are covered (`test_orders_are_isolated`, `test_risk_routes_are_isolated`, `test_alerts_are_isolated`, `test_explanations_are_isolated`, `test_notification_recipient_verification_is_isolated`, `test_audit_logs_and_ai_usage_are_isolated`). FX routes are authenticated (`test_fx_routes_require_auth`); `fx_rates` is a global table without `workspace_id` (D-006), so observations are not tenant-scoped. `tests/unit/test_auth_routes.py` fails if a new `/api/v1` route outside `/api/v1/auth/` has no named isolation test.

Alert acknowledge/resolve and explanation generate mutations require CSRF. Cross-workspace alert/explanation ids return `404`.

## OpenAI explanation privacy (Stage 12)

Outbound explanation requests never include user emails, workspace/company names, vendor names, customer data, or free-text notes. Product names are included only when `AI_SEND_PRODUCT_NAMES=true` (default false); otherwise the label is `this product`. API keys stay server-side (`OPENAI_API_KEY` as `SecretStr`). Provider responses are untrusted until §12.5 validation. Logs must not record API keys or full prompt payloads. Dashboard numbers remain snapshot fields, not model prose.

## External FX data

When `FX_PROVIDER=cbn_nfem`, the worker/API calls the public CBN NFEM JSON feed with a fixed User-Agent and timeout (`FX_HTTP_TIMEOUT_S`). No API key is stored. Responses are validated before persistence. Failures keep the last good observation and mark stale. Manual entry stores an owner-supplied rate with provenance (`source=manual`). Rate series must not mix `rate_type` values.

## Password reset and email

Reset tokens are single-use, hashed, and short-lived. The request response is empty for every email. The confirm error is the same for an unknown, expired, or used token.

Stage 13 delivers reset mail through the SMTP provider when configured. Tokens are never logged or returned in HTTP bodies. Alert notification recipients use `notification_recipients` verification, not `users.email_verified_at`. Logs must not include SMTP passwords, message bodies, or raw tokens. See `docs/NOTIFICATIONS.md` and D-029.

## Audit

Sign-in, logout, revoke-all, registration, password reset, settings changes, catalog create/update/archive/link changes, successful stock adjustments, onboarding advances, sales import upload/commit, alert lifecycle, explanation creation, AI usage-cap blocks (`ai_cap_blocked`), and FX manual/refresh mutations append to `audit_log`. Stock audit rows record actor, workspace, product balance before/after, delta, reason, and optional `source_ref`. Failed login rows do not store the submitted email or password. Cap-block and FX audit payloads omit API keys, prompts, SMTP credentials, and provider secrets. The audit table is append-only for `UPDATE` and `DELETE`. `TRUNCATE` by the table owner is still not blocked.

Authenticated workspace owners may read their own rows via `GET /api/v1/audit-logs` (bounded pagination; allowlisted `action` / `entity_type` filters only). Workspace id is taken from the session, never from the client. There is no audit mutation or delete API.

CSV uploads are size-capped, extension-checked, UTF-8 decoded, and hashed (`file_sha256`). Cell values that begin with `= + - @` are neutralized with a leading `'` before staging. Uploaded file bytes are not retained after parse; only staged row JSON remains.

## Stock ledger

`stock_adjustments` is append-only at the database: triggers reject `UPDATE` and `DELETE` (Stage 1). The repository exposes append and read only. Actor identity and `balance_after` come from the authenticated session and locked product row, not from the client. Concurrent adjustments on one product serialize with `SELECT … FOR UPDATE`. A rejected adjustment (including insufficient stock) rolls back balance, ledger, and transactional audit together.

## Rate limiting and addresses

The limiter is in-memory and **single-process only**. Counters are not shared across API replicas. Adding Redis or another shared store for multi-process limiting is explicitly out of Stage 14 scope (D-009 / D-030).

It is applied to signup, login, password reset, CSV upload, and explanation-generation `POST` routes (`/products/{id}/explanation/generate` and `/risk-snapshots/{id}/explanation/generate`). Explanation limits use defaults `EXPLANATION_RATE_LIMIT_ATTEMPTS=30` per `EXPLANATION_RATE_LIMIT_WINDOW_SECONDS=600`, keyed by authenticated user id plus socket IP. Exceeded limits return HTTP `429` with error code `rate_limited` and a `Retry-After` header (seconds, ≥ 1). Blocked generate requests do not call OpenAI, do not enqueue `explanation.generate` jobs, and do not create usage meter rows beyond the rate-limit path (the limiter runs before the handler).

### Proxy / client IP

The key uses the ASGI socket peer address (`request.client.host`). Behind a reverse proxy that address is usually the proxy, not the end client. **`X-Forwarded-For` and similar headers are not trusted.** Blindly trusting forwarded headers would let clients spoof identities and bypass limits.

A future trusted-proxy deployment must:

1. Terminate TLS at a known proxy (for example Caddy).
2. Configure the application to accept forwarded client IP **only** from that proxy’s address(es).
3. Prefer the rightmost trusted hop or a single set client IP header the proxy overwrites, never an unvalidated client-supplied chain.
4. If multiple API processes run, provide shared rate-limit state (not implemented here).

Until that configuration exists, operators should treat socket-IP limiting as best-effort per process.

## Headers

Responses set `X-Content-Type-Options`, `Referrer-Policy`, and a restrictive `Content-Security-Policy`. `Strict-Transport-Security` is set when `APP_ENV=production`. Caddy is not configured; that remains a later deployment task.

## OpenAPI security metadata (Stage 15)

`docs/openapi.json` documents `SessionCookie`, `CsrfHeader`, and `OpsToken` security schemes and attaches them to operations that use those controls at runtime (D-036). Documenting authentication in OpenAPI does **not** replace cookie validation, CSRF checks, or ops-token comparison in application code. Tenant isolation still comes only from the authenticated session workspace, never from a client-supplied workspace id.
