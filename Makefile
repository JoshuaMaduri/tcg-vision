.PHONY: help setup up down logs ps migrate test lint backend-test vision-test frontend-test

help:  ## List targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-16s %s\n", $$1, $$2}'

setup:  ## Create local venvs and install all dependencies
	cd backend && python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
	cd vision && python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
	cd frontend && npm ci
	test -f .env || cp .env.example .env

up:  ## Build and start the full stack, waiting for health checks
	docker compose up -d --build --wait

down:  ## Stop the stack (keeps the database volume)
	docker compose down

logs:  ## Follow service logs
	docker compose logs -f

ps:  ## Show service health
	docker compose ps

migrate:  ## Apply database migrations from the host
	cd backend && .venv/bin/alembic upgrade head

lint:  ## Lint and type-check everything
	cd backend && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy app tests
	cd vision && .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy src tests
	cd frontend && npm run lint && npm run typecheck

backend-test:  ## Backend tests (integration tests need TCG_TEST_DATABASE_URL / TCG_TEST_REDIS_URL)
	cd backend && .venv/bin/pytest

vision-test:  ## Vision engine tests
	cd vision && .venv/bin/pytest

frontend-test:  ## Frontend unit tests
	cd frontend && npm test

test: backend-test vision-test frontend-test  ## Run all test suites
