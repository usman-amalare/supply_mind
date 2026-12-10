#!/usr/bin/env python3
"""Export the frozen OpenAPI 3.1 document to docs/openapi.json.

Uses the real FastAPI application factory with test-safe settings. Does not open
a database connection or load production secrets beyond placeholder values.

Run from the repository root:

    cd backend && uv run python ../scripts/export_openapi.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_SRC = ROOT / "backend" / "src"
if str(BACKEND_SRC) not in sys.path:
    sys.path.insert(0, str(BACKEND_SRC))

from supplymind.api.openapi import build_openapi_schema, deterministic_openapi_json  # noqa: E402
from supplymind.main import create_app  # noqa: E402


def _build_settings():  # type: ignore[no-untyped-def]
    # Local import keeps the script usable when tests.support is on the path.
    backend_root = ROOT / "backend"
    if str(backend_root) not in sys.path:
        sys.path.insert(0, str(backend_root))
    from tests.support import build_settings

    return build_settings(
        app_env="test",
        app_secret="openapi-export-secret-0123456789ab",
        database_url="postgresql+psycopg://supplymind:supplymind@127.0.0.1:5432/supplymind",
        frontend_origins="http://localhost:5173",
    )


def main() -> int:
    output = ROOT / "docs" / "openapi.json"
    app = create_app(_build_settings())
    # Prefer the uncached builder so export does not depend on prior requests.
    schema = build_openapi_schema(app)
    text = deterministic_openapi_json(schema)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(text, encoding="utf-8", newline="\n")
    paths = schema.get("paths") or {}
    components = schema.get("components") or {}
    schemas = components.get("schemas") or {}
    print(f"Wrote {output.relative_to(ROOT)} paths={len(paths)} schemas={len(schemas)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
