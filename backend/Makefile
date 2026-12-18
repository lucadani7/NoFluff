.PHONY: help lint format-check format test-unit test openapi ci

OPENAPI_OUT ?= ../contracts/openapi.json

help: ## Show available targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

lint: ## Run ruff check without modifying files
	uv run ruff check .

format-check: ## Check formatting with ruff (Pint --test equivalent)
	uv run ruff format --check .

format: ## Format code and apply safe lint fixes with ruff
	uv run ruff format .
	uv run ruff check --fix .

test-unit: ## Run pure evaluator unit tests (no Django/DB)
	uv run pytest evaluator/tests

test: ## Run the full pytest suite
	uv run pytest

openapi: ## Deterministically export the OpenAPI schema to contracts/openapi.json
	@mkdir -p $(dir $(OPENAPI_OUT))
	uv run python -c 'import json, pathlib; from config.urls import api; schema = api.get_openapi_schema(); pathlib.Path("$(OPENAPI_OUT)").write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")'

ci: lint format-check test-unit test ## Run local CI checks