# ADR-0001: Engineering Foundation Baseline

- **Date:** 1 January 2027
- **Status:** Accepted (foundation setup only; product features remain blocked)
- **Approver:** Founder
- **Parent Reference:** `../Documentation/MASTER_DECISION_REGISTER.md` (Sections 5, 10, 12, and 13)

## Context

The company has not yet completed customer discovery or validated a final product hypothesis. Two hypotheses remain under evaluation:

1. **Trading-System Release Verification Platform** (preferred hypothesis).
2. **Trading Incident Reconstruction Workbench** (retained alternative hypothesis).

Per `MASTER_DECISION_REGISTER.md` §12, product-specific feature coding is prohibited until customer validation, scope reconciliation, and schema/security design gates are satisfied. However, both hypotheses share the same product-agnostic engineering backbone (configuration, structured logging, error handling, database plumbing, testing, quality checks, packaging, and CI).

## Decisions

| ID | Decision | Rationale |
| --- | --- | --- |
| `APPR-01` | Build a strictly product-agnostic foundation prior to customer validation; keep all product-specific feature coding prohibited. | Eliminates throwaway work while honouring validation-before-build discipline. |
| `APPR-02` | Initialise Git inside `Source Code/` as a local-only repository initially. | Keeps source code separated from `.pages`/`.docx`/research assets and avoids premature public/remote exposure. |
| `APPR-03` | Use neutral working package name `qc_platform`. | Avoids locking an unselected company or product brand into code. |
| `APPR-04` | Target Python `3.12` (verified against local tooling and dependency compatibility). | Mature, security-maintained release with broad library compatibility. |
| `APPR-05` | Use `uv`, `pyproject.toml`, and `uv.lock`. | Standard PEP 621 metadata with deterministic locking and high reversibility. |
| `APPR-06` | Use SQLAlchemy `2.0` and `psycopg` v3 synchronously. | Simple, maintainable, standard PostgreSQL access layer; avoids premature async complexity. |
| `APPR-07` | Use `mypy` for static type checking and `structlog` for structured logging. | Clear type contracts and composable JSON logging with secret redaction. |
| `APPR-08` | Use `Makefile` as the uniform task runner. | Available by default on macOS and Linux with no extra tool required. |
| `APPR-09` *(Modified)* | Include only a minimal FastAPI application with health, readiness, and version endpoints; avoid unnecessary API abstractions. | Keeps the ASGI surface clean and reusable without over-engineering. |
| `APPR-10` | Defer React/Next.js frontend scaffolding. | Avoids unused dependencies and premature UI commitments before UX/product validation. |
| `APPR-11` *(Modified)* | Do **not** implement tenancy or tenant-specific abstractions yet; keep `request_id` and optional `actor_id` only. | Defers `CON-02` complexity until customer deployment/tenancy requirements are validated. |
| `APPR-12` | Prepare GitHub Actions CI configuration in Stage 6, without publishing or connecting a remote repository yet. | Ensures local-to-CI parity while keeping the repository private and local until ready. |

## Explicit Exclusions

- No product-specific features, domain database tables, or event/scenario schemas.
- No multi-tenant models, RLS policies, or customer integrations.
- No AI/LLM features, frontend code, or live-execution/broker connectivity.
- No Redis, Kafka, TimescaleDB, MongoDB, Cassandra, or Kubernetes.

## Consequences

- Every foundation module built under Stages 1–6 remains reusable under either product hypothesis.
- Introducing real product functionality requires a separate product/schema/security approval after customer validation.
- Revisit `APPR-06` (sync vs. async) and `APPR-11` (tenancy) only if measured workloads or validated customer deployment requirements justify change.
