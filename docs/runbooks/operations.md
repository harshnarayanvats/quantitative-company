# Local Operations Runbook

This runbook covers local development of the product-agnostic foundation. It is not a production operating procedure.

## Prerequisites and setup

Install Python 3.12, `uv`, Docker with Docker Compose, GNU Make, and Gitleaks. From the repository root:

```sh
cp .env.example .env
make setup
```

`make setup` creates/synchronizes the virtual environment from `uv.lock` and installs the pre-commit hooks when available. `.env` contains local-only placeholders and is ignored by Git. Change these placeholders only for your local environment.

Start the API with `uv run --no-sync python -m qc_platform serve`. In a second terminal, check `http://127.0.0.1:8000/healthz` and `http://127.0.0.1:8000/readyz`.

## PostgreSQL lifecycle and migrations

Start PostgreSQL and wait for its health check:

```sh
make db-up
make db-logs
```

Stop PostgreSQL while preserving the local data volume:

```sh
make db-down
```

Apply migrations using the migration role:

```sh
make migrate
```

`make migrate` uses `MIGRATION_DATABASE_URL` from the shell when exported; otherwise it uses the local placeholder URL in the Makefile. The application role is for runtime queries and does not have schema-creation privileges. Do not run migrations with the application role.

Compose initializes roles only when it creates a fresh PostgreSQL data directory. If local placeholder passwords or role settings changed after the volume was created, the existing volume is not reinitialized. For a disposable local database only, reset it with `docker compose down --volumes`, then run `make db-up` and `make migrate` again. This deletes all data in the local volume.

## Tests and quality checks

Fast non-integration tests:

```sh
make test
make test-cov
```

PostgreSQL integration tests:

```sh
make db-up
make migrate
make test-int
```

The integration target uses `DATABASE_URL` and `MIGRATION_DATABASE_URL` from the shell if set; its defaults match `.env.example`. If using a different port or credentials, export both URLs before running the target.

Run formatting, lint, typing, coverage, secret scanning, and dependency auditing:

```sh
make format-check
make lint
make typecheck
make test-cov
make security
```

Or run all of those non-integration gates with `make check`. `make security` needs Gitleaks on `PATH`; pip-audit is installed in the development group. Run `make test-security` for the repository's pytest hygiene checks alone.

## Build and run the Docker image

Build the local image:

```sh
make docker-build
```

Run it for a liveness smoke check (no database is configured in this example):

```sh
docker run --rm --name qc-platform-local \
  -p 8000:8000 \
  -e APP_ENV=development \
  -e HOST=0.0.0.0 \
  qc_platform:local
```

In another terminal, check `curl -i http://127.0.0.1:8000/healthz`. This standalone example has no database, so `/readyz` is expected to return `503` with `database: unconfigured`. Stop it with Ctrl-C (or `docker stop qc-platform-local` when running detached).

For a database-backed container, set `DATABASE_URL` to a URL reachable from inside the container and set `HOST=0.0.0.0`. The URL in `.env.example` uses `127.0.0.1`, which refers to the container itself when passed to Docker; it will not reach the host's PostgreSQL service.

## Health and readiness

- `GET /healthz` returns `200` when the API process responds. It does not check PostgreSQL. The Docker image health check calls this endpoint.
- `GET /readyz` returns `200` only when `DATABASE_URL` is configured and PostgreSQL accepts a connection. It returns `503` when the URL is absent or PostgreSQL is unavailable.
- `GET /version` returns the service name, version, and configured environment.

For local checks, use:

```sh
curl -i http://127.0.0.1:8000/healthz
curl -i http://127.0.0.1:8000/readyz
curl -i http://127.0.0.1:8000/version
```

A healthy Docker liveness status does not imply database readiness.

## Local database backup and restore

Backups are local development artifacts. Store them under the ignored `data/` directory and do not put customer or production data here.

Create a custom-format backup:

```sh
mkdir -p data/backups
docker compose exec -T postgres pg_dump \
  -U qc_bootstrap -d qc_platform --format=custom \
  > data/backups/qc_platform.dump
```

Restore that backup to the local database:

```sh
docker compose exec -T postgres pg_restore \
  -U qc_bootstrap -d qc_platform --clean --if-exists --no-owner \
  < data/backups/qc_platform.dump
```

Restore replaces matching objects in the target database. Use it only against the intended local development database. The backup does not contain PostgreSQL roles; Compose's initialization creates those roles when the local volume is first initialized.

## Environment variables and credentials

- Keep real credentials out of source files, shell history, issue reports, screenshots, and logs. Never place broker, exchange, customer, or production credentials in this repository.
- `.env.example` contains placeholders. Copy it to `.env`; do not commit `.env` or backups.
- Prefer temporary shell exports for local overrides. Avoid printing `DATABASE_URL`, `MIGRATION_DATABASE_URL`, or the contents of `.env` in command output.
- Use separate application and migration URLs. The migration account is allowed to create schema objects; the application account is not.
- CI uses disposable test-only PostgreSQL values and does not read repository or organization secrets.

## Common troubleshooting

| Symptom | Checks and response |
| --- | --- |
| Docker daemon unavailable | Start Docker Desktop or the local Docker service, then run `docker compose ps` and retry `make db-up`. |
| PostgreSQL does not become healthy | Run `make db-logs`; check whether port 5432 is already occupied and whether Compose is using the intended `.env` values. |
| Connection refused or authentication fails | Confirm `make db-up` completed, verify both database URLs, and check whether an old volume still has credentials from its first initialization. |
| Migration URL missing | Export `MIGRATION_DATABASE_URL` or run `make migrate` with the local defaults. Do not put the URL in `alembic.ini`. |
| Integration tests fail before connecting | Ensure both `DATABASE_URL` and `MIGRATION_DATABASE_URL` refer to the local PostgreSQL service and use the expected least-privilege roles. |
| `readyz` returns 503 | Check `DATABASE_URL` and database reachability. A 200 from `/healthz` only confirms that the API process is alive. |
| Port already in use | Change `POSTGRES_PORT` for Compose and export matching database URLs. Change `PORT` for the API if 8000 is occupied. |
| `uv sync --locked` fails | Check Python 3.12 and the committed `uv.lock`. If dependencies were intentionally changed, regenerate and review the lockfile as a separate dependency change. |
| Gitleaks not found locally | Install Gitleaks and ensure `gitleaks` is on `PATH`, then rerun `make security`. |

## Operational boundary

The commands above support local development only. Passing local checks does not establish production readiness. There is no deployment workflow, production database procedure, production secret-management setup, authentication, tenancy, or trading functionality in this stage.
