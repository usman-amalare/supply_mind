# Frontend

**Canonical location:** `frontend/` — the only maintained SupplyMind web application.

Next.js App Router + React 19 + TypeScript + Tailwind CSS v4. Stage 15 OpenAPI TypeScript contracts are preserved. Landing and dashboard designs come from Claude’s approved UI work.

## Status

| Area | Status |
|---|---|
| Marketing landing `/` | Implemented (visual) |
| Auth forms `/sign-in`, `/sign-up` | Wired to `/api/v1/auth/*` (Stage 16B1) |
| Workspace UI `/app/*` | **Session-gated** (16B1); screen bodies may still use labelled demo data |
| Backend-backed inventory/risk/alerts | Not started (Stage 16 follow-on) |
| OpenAPI contracts | Stage 15 tooling preserved |

Do not treat the polished `/app` screens as a completed Stage 16 backend integration.

## Stack

| Piece | Choice |
|---|---|
| Framework | Next.js 16 (App Router) |
| UI | React 19, Tailwind v4, Lucide, Schibsted Grotesk |
| API types | `openapi-typescript@7.10.1` → `src/api/schema.d.ts` (never hand-edit) |

## Development

```bash
cd frontend
cp .env.example .env.local   # NEXT_PUBLIC_API_BASE_URL
npm ci
npm run dev                  # http://localhost:3000
```

Allowlist the frontend origin in backend `FRONTEND_ORIGINS` (e.g. `http://localhost:3000`).

## Build and quality

```bash
npm run typecheck   # also npm run lint (tsc only; no ESLint config yet)
npm run test        # vitest — API client / session foundation
npm run build
npm run generate:api
npm run check:api
```

From repo root: `make generate-api`, `make check-api`, `make check-openapi`.

## Main routes

| Route | Role |
|---|---|
| `/` | Marketing landing |
| `/sign-in`, `/sign-up` | Auth forms → FastAPI |
| `/app` | Demo overview |
| `/app/inventory` | Demo inventory list |
| `/app/inventory/[sku]` | Demo product detail |
| `/app/risk` | Demo risk analysis |
| `/app/alerts` | Demo alerts |
| `/app/suppliers` | Demo suppliers |

## Organisation

```text
src/app/
  page.tsx                 # landing
  sign-in/, sign-up/       # auth
  (workspace)/app/         # demo dashboard (route group)
src/components/marketing/  # landing design system
src/components/dash/       # dashboard UI + demo.ts
src/components/auth/       # auth chrome
src/lib/api/               # central HTTP client, CSRF, auth helpers
src/api/schema.d.ts        # generated contracts
scripts/compare-schema.mjs
```

## Demo-data rules

- Dashboard data lives in `src/components/dash/demo.ts` and marketing preview data.
- Screens label demo content and state that actions do not persist.
- No client-side risk calculation. No invented API endpoints.
- `/app` is **not** authentication-protected yet.

## Cookies / CSRF (auth forms)

- Session: HttpOnly cookie via `credentials: "include"`.
- CSRF: in-memory token from register/login or `GET /api/v1/auth/csrf`, sent as `X-CSRF-Token`.
- Never store session tokens in `localStorage`.

## OpenAPI drift

1. Change backend routes → export OpenAPI.
2. `npm run generate:api` and commit `docs/openapi.json` + `src/api/schema.d.ts`.
3. CI runs `make check-openapi` and `make check-api`.

## Remaining Stage 16 work

- Gate `/app` on a real session.
- Replace demo data with typed API services.
- Onboarding wizard, mutations, live risk/alerts/explanations.
- ESLint / component tests as needed.
