# syntax=docker/dockerfile:1

FROM python:3.12-slim AS builder

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app

# Pin exact uv version matching local tooling.
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv

COPY pyproject.toml uv.lock README.md ./
COPY src ./src

# Install runtime dependencies only (no dev/test/lint tooling in final image).
RUN uv sync --locked --no-dev --no-editable


FROM python:3.12-slim AS runtime

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8000 \
    APP_ENV=production \
    LOG_JSON=true

RUN groupadd --gid 10001 qc \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin qc

WORKDIR /app

# Copy immutable virtualenv owned by root; runtime user only has read/execute access.
COPY --from=builder /app/.venv /app/.venv

USER 10001:10001

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"

CMD ["python", "-m", "qc_platform", "serve"]
