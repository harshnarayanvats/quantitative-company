.DEFAULT_GOAL := help

UV := uv
RUN := $(UV) run --no-sync
PYTHON_VERSION := 3.12

.PHONY: help setup format format-check lint typecheck test test-cov test-security security check

help: ## Show available development targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

setup: ## Sync locked Python 3.12 environment and install pre-commit hooks if available
	$(UV) sync --locked --python $(PYTHON_VERSION)
	@if $(RUN) which pre-commit >/dev/null 2>&1; then \
		$(RUN) pre-commit install; \
	elif command -v pre-commit >/dev/null 2>&1; then \
		pre-commit install; \
	else \
		echo "NOTE: pre-commit is not installed yet; skipping hook installation."; \
	fi

format: ## Format Python code with Ruff
	$(RUN) ruff format .

format-check: ## Check Python formatting without modifying files
	$(RUN) ruff format --check .

lint: ## Run Ruff linter (including security rules)
	$(RUN) ruff check .

typecheck: ## Run strict mypy type checking
	$(RUN) mypy

test: ## Run fast non-integration tests
	$(RUN) pytest -m "not integration"

test-cov: ## Run non-integration tests with branch coverage enforcement
	$(RUN) pytest -m "not integration" --cov=qc_platform --cov-report=term-missing

test-security: ## Run security hygiene pytest suite
	$(RUN) pytest -m security

security: ## Run Gitleaks secret scan and pip-audit vulnerability scan
	@command -v gitleaks >/dev/null 2>&1 || { \
		echo "ERROR: gitleaks is not installed. Install it before running security scans."; \
		exit 1; \
	}
	@gitleaks detect --source . --redact --no-banner --exit-code 1
	@if $(RUN) python -c "import pip_audit" >/dev/null 2>&1; then \
		$(UV) export --frozen --no-emit-project --format requirements-txt | \
			$(RUN) pip-audit --requirement /dev/stdin --strict; \
	else \
		echo "ERROR: pip-audit is not installed in the uv environment."; \
		exit 1; \
	fi

check: format-check lint typecheck test-cov security ## Run all quality, test, and security gates
