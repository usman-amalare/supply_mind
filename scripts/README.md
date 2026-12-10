# Scripts

## Contract export (Stage 15)

| Script | Purpose |
|---|---|
| `export_openapi.py` | Write deterministic `docs/openapi.json` from the FastAPI app |
| `check_openapi_drift.py` | Exit non-zero if the committed OpenAPI artifact is stale |

```bash
cd backend && uv run python ../scripts/export_openapi.py
cd backend && uv run python ../scripts/check_openapi_drift.py
```

Uses test-safe settings via `tests.support.build_settings`. Does not require a live database connection for schema export.

## Not started

- Synthetic demo seed (must stay labelled synthetic)
- Risk-engine reference-case tools
- `scripts/run_backtest.py` (Section 10.8)
