#!/usr/bin/env python3
"""Fail if docs/openapi.json does not match the live FastAPI OpenAPI document."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_SRC = ROOT / "backend" / "src"
if str(BACKEND_SRC) not in sys.path:
    sys.path.insert(0, str(BACKEND_SRC))
backend_root = ROOT / "backend"
if str(backend_root) not in sys.path:
    sys.path.insert(0, str(backend_root))

from supplymind.api.openapi import build_openapi_schema, deterministic_openapi_json  # noqa: E402
from supplymind.main import create_app  # noqa: E402
from tests.support import build_settings  # noqa: E402


def main() -> int:
    frozen = ROOT / "docs" / "openapi.json"
    if not frozen.is_file():
        print(f"missing {frozen}", file=sys.stderr)
        return 1
    app = create_app(
        build_settings(
            app_env="test",
            app_secret="openapi-export-secret-0123456789ab",
            database_url="postgresql+psycopg://supplymind:supplymind@127.0.0.1:5432/supplymind",
            frontend_origins="http://localhost:5173",
        )
    )
    generated = deterministic_openapi_json(build_openapi_schema(app))
    committed = frozen.read_text(encoding="utf-8")
    if committed != generated:
        print(
            "OpenAPI drift detected. Run: cd backend && uv run python ../scripts/export_openapi.py",
            file=sys.stderr,
        )
        return 1
    print(f"OpenAPI artifact matches application ({frozen.relative_to(ROOT)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
