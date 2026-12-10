.PHONY: setup lint format typecheck test test-backend test-frontend e2e migrate dev worker check audit export-openapi check-openapi generate-api check-api

setup:
	cd backend && uv sync --all-groups

lint:
	cd backend && uv run ruff check src tests
	cd backend && uv run ruff format --check src tests

format:
	cd backend && uv run ruff format src tests
	cd backend && uv run ruff check --fix src tests

typecheck:
	cd backend && uv run mypy

test-backend:
	cd backend && uv run pytest

test: test-backend

test-frontend:
	@echo "Frontend UI tests are Stage 16. Stage 15 only checks generated API contracts."
	cd frontend && npm ci && npm run check:api

e2e:
	@echo "End-to-end tests are not runnable: Playwright has not been initialized."
	@exit 1

migrate:
	cd backend && uv run alembic upgrade head

dev:
	docker compose -f deploy/dev/compose.yml up

worker:
	cd backend && uv run python -m supplymind.worker

export-openapi:
	cd backend && uv run python ../scripts/export_openapi.py

check-openapi:
	cd backend && uv run python ../scripts/check_openapi_drift.py

generate-api: export-openapi
	cd frontend && npm ci && npm run generate:api

check-api:
	cd frontend && npm ci && npm run check:api

check: lint typecheck test-backend audit check-openapi check-api

audit:
	cd backend && uv run bandit -c pyproject.toml -r src/supplymind
	cd backend && uv run pip-audit
