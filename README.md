# qc_platform — Engineering Foundation

> **Status: Pre-validation engineering foundation.** Stages 1–5 are complete. Stage 6 adds CI and operational documentation. Customer demand and product direction remain unvalidated; this repository contains no product-specific features, domain database tables, or live-trading connectivity.

## Purpose

This repository is a reusable, product-agnostic foundation for the product hypotheses recorded in `../Documentation/MASTER_DECISION_REGISTER.md`. Strategic, research, product, architecture, and security documents remain in their parent folders and are not duplicated here.

## Current foundation

- Python 3.12 managed with `uv`, `pyproject.toml`, and the committed `uv.lock`.
- SQLAlchemy 2, psycopg 3, and Alembic for PostgreSQL access and migrations.
- A minimal FastAPI app with liveness, readiness, and version endpoints.
- Ruff, strict mypy, pytest with an 80% branch-coverage floor, Gitleaks, and pip-audit.
- A PostgreSQL 17 Docker Compose service with separate bootstrap, migration, and application roles.
- A non-root Docker runtime image.

See [the operational runbook](docs/runbooks/operations.md) for local setup, database operations, tests, container checks, and troubleshooting.

## Local setup

Prerequisites: Python 3.12, `uv`, Docker with Compose, GNU Make, and Gitleaks for the full local security gate.

```sh
cp .env.example .env
make setup
make db-up
make migrate
```

The `.env.example` values are local placeholders. They are not credentials for any shared or production system.

Start the API with `uv run --no-sync python -m qc_platform serve`. In a second terminal, check `http://127.0.0.1:8000/healthz` and `http://127.0.0.1:8000/readyz`.

## Tests and checks

```sh
make test                 # Non-integration pytest suite
make test-cov             # Non-integration suite with branch coverage
make db-up && make migrate && make test-int
make check                # Formatting, Ruff, strict mypy, coverage, and security scans
```

`make check` requires Gitleaks on `PATH`. PostgreSQL integration tests require the local database and the two application/migration database URLs; the defaults in the Makefile match `.env.example`.

## GitHub Actions CI

`.github/workflows/ci.yml` runs on pushes to `main` and pull requests targeting `main`. It has three jobs:

1. **Quality and unit tests:** install Python 3.12 and locked dependencies, check Ruff formatting and lint, run strict mypy, and run the non-integration pytest suite with branch coverage enforcement.
2. **Secret and dependency scans:** scan repository history with Gitleaks and audit the locked dependency export with pip-audit.
3. **PostgreSQL integration tests:** start PostgreSQL 17, initialize the repository's least-privilege roles, apply Alembic migrations, and run the integration tests.

CI verifies the committed Python dependency lock, code style, static typing, the current unit/repository test suite, known dependency advisories, common committed secrets, and PostgreSQL behavior covered by the integration tests. It does **not** build or publish the Docker image, deploy the service, test other operating systems or Python versions, verify production configuration or credentials, or establish security/compliance certification, performance, scale, or product correctness.

## Development and production readiness

Successful local checks mean the development environment and tested foundation components are working. Successful CI means the listed checks passed for that commit. Neither result establishes production readiness. The runtime image is non-root and has a Docker liveness check, but the application has no authentication, tenancy, product workflows, production deployment configuration, operational monitoring, or production incident process. Do not connect it to real trading systems or customer data.

## Engineering decisions and boundaries

See [ADR-0001](docs/adr/0001-engineering-foundation-baseline.md) for the initial foundation decisions.

- Read-only / non-execution posture; never store broker, exchange, or trading credentials.
- Synthetic data only during development; never commit `.env`, secrets, or customer data.
- Never place confidential data or credentials into AI prompts.
- No claims of compliance certifications, high-frequency-trading readiness, or production maturity.
