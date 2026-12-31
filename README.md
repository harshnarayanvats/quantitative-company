# qc_platform — Engineering Foundation

> **Status: Pre-validation engineering foundation (Stage 1 skeleton).**  
> Customer demand has **not** been validated, no customer interviews have been completed, and no final product direction has been commercially committed. This repository contains **no product-specific features**, **no domain database tables**, and **no live-trading connectivity**.

## Purpose

This repository establishes a reusable, production-oriented, **product-agnostic** foundation capable of supporting either validated product hypothesis documented in `../Documentation/MASTER_DECISION_REGISTER.md`:

1. **Trading-System Release Verification Platform** (preferred hypothesis — unvalidated)
2. **Trading Incident Reconstruction Workbench** (retained alternative hypothesis — unvalidated)

Strategic, research, product, architecture, and security documents remain in their parent folders outside `Source Code/` and are not duplicated here.

## Approved Foundation Decisions

Recorded in [docs/adr/0001-engineering-foundation-baseline.md](docs/adr/0001-engineering-foundation-baseline.md):

- **Git:** Local-only repository in `Source Code/` (`main` branch; no remote connected yet).
- **Package:** `qc_platform` (`src/` layout).
- **Runtime:** Python `3.12` managed with `uv`, `pyproject.toml`, and `uv.lock`.
- **Database layer:** SQLAlchemy `2.0` + `psycopg` v3 (synchronous) + Alembic.
- **API:** Minimal FastAPI application (health, readiness, and version endpoints only — planned for Stage 5).
- **Quality & observability:** `mypy`, `ruff`, `pytest`, and `structlog`.
- **Task runner:** `Makefile` (planned for Stage 2).
- **Deferred:** React/Next.js frontend, multi-tenancy/tenant abstractions, domain tables, product adapters, AI modules, and external CI publishing.

## Boundaries & Security Rules

- Read-only / non-execution posture; never store broker, exchange, or trading credentials.
- Synthetic data only during development; never commit `.env`, secrets, or customer data.
- Never place confidential data or credentials into AI prompts.
- No claims of compliance certifications (e.g., SOC 2, ISO 27001), HFT readiness, or production maturity.

## Current Stage Status

- **Stage 1 (In Progress):** Repository skeleton, governance files, `.gitignore`, `.env.example`, `pyproject.toml`, ADR-0001. Pending `uv` installation to generate `uv.lock` and Git identity configuration for initial commit.
- **Stages 2–6:** Not started.
