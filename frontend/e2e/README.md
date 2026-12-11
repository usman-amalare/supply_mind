# SupplyMind frontend E2E

## Default suite (no live API)

`npx playwright test` starts the Next.js production server (`npm run start` after `npm run build`) and covers:

- Marketing landing
- Sign-in / sign-up reachability
- Unauthenticated redirect away from `/app` and `/admin` gate behaviour

These tests do **not** prove cookie sessions, onboarding, inventory, risk, alerts, or AI explanations.

## Full product workflow (optional)

Requires:

1. FastAPI with migrations applied and `FRONTEND_ORIGINS` including the Next origin
2. `NEXT_PUBLIC_API_BASE_URL` pointing at that API
3. `E2E_FULL=1` and a built frontend

Run:

```bash
npm run build
npx playwright test e2e/full-workflow.spec.ts
```

Live Gemini calls must stay disabled in CI (`AI_PROVIDER` unconfigured or caps unset). Use the deterministic fallback path.
