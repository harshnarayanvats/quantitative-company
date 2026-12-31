"""Minimal FastAPI application factory following APPR-09."""

import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy import Engine
from starlette.exceptions import HTTPException as StarletteHTTPException

from qc_platform import __version__
from qc_platform.config import AppEnv, Settings
from qc_platform.context import RequestContext, new_request_id, request_context
from qc_platform.db import check_database_connection, create_db_engine
from qc_platform.errors import AppError, DependencyUnavailableError
from qc_platform.logging import configure_logging, get_logger

_REQUEST_ID_HEADER = "X-Request-ID"
_logger = get_logger(__name__)


def _resolve_request_id(header_value: str | None) -> str:
    if header_value is None:
        return new_request_id()
    try:
        return RequestContext(request_id=header_value).request_id
    except ValueError:
        return new_request_id()


def _current_request_id(request: Request) -> str | None:
    value = getattr(request.state, "request_id", None)
    return value if isinstance(value, str) else None


def create_app(
    *,
    settings: Settings | None = None,
    engine: Engine | None = None,
) -> FastAPI:
    """Create a minimal FastAPI app exposing /healthz, /readyz, and /version only."""
    effective_settings = settings if settings is not None else Settings()
    configure_logging(settings=effective_settings)

    is_production = effective_settings.app_env is AppEnv.PRODUCTION

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        owned_engine: Engine | None = None
        if engine is not None:
            application.state.db_engine = engine
        elif effective_settings.database_url is not None:
            owned_engine = create_db_engine(effective_settings)
            application.state.db_engine = owned_engine
        else:
            application.state.db_engine = None
        try:
            yield
        finally:
            if owned_engine is not None:
                owned_engine.dispose()

    app = FastAPI(
        title=effective_settings.app_name,
        version=__version__,
        docs_url=None if is_production else "/docs",
        redoc_url=None if is_production else "/redoc",
        openapi_url=None if is_production else "/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = effective_settings
    app.state.db_engine = engine

    @app.middleware("http")
    async def request_context_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        req_id = _resolve_request_id(request.headers.get(_REQUEST_ID_HEADER))
        request.state.request_id = req_id
        start = time.monotonic()
        with request_context(request_id=req_id):
            response = await call_next(request)
            duration_ms = round((time.monotonic() - start) * 1000, 2)
            _logger.info(
                "http_request_completed",
                method=request.method,
                path=request.url.path,
                status_code=response.status_code,
                duration_ms=duration_ms,
            )
        response.headers[_REQUEST_ID_HEADER] = req_id
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        req_id = _current_request_id(request)
        _logger.warning("application_error", code=exc.code, status_code=exc.status_code)
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_public_payload(request_id=req_id).to_dict(),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        req_id = _current_request_id(request)
        payload: dict[str, str] = {"code": "http_error", "message": str(exc.detail)}
        if req_id is not None:
            payload["request_id"] = req_id
        return JSONResponse(status_code=exc.status_code, content=payload)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, _exc: Exception) -> JSONResponse:
        req_id = _current_request_id(request)
        _logger.exception("unhandled_exception")
        return JSONResponse(
            status_code=500,
            content=AppError().to_public_payload(request_id=req_id).to_dict(),
        )

    @app.get("/healthz", tags=["system"])
    def healthz() -> dict[str, str]:
        """Liveness check (does not query downstream dependencies)."""
        return {"status": "ok"}

    @app.get("/readyz", tags=["system"])
    def readyz(request: Request) -> JSONResponse:
        """Readiness check verifying live PostgreSQL connectivity safely."""
        req_id = _current_request_id(request)
        db_engine: Engine | None = request.app.state.db_engine
        if db_engine is None:
            payload: dict[str, str] = {"status": "not_ready", "database": "unconfigured"}
            if req_id is not None:
                payload["request_id"] = req_id
            return JSONResponse(status_code=503, content=payload)
        try:
            check_database_connection(db_engine)
        except DependencyUnavailableError:
            payload = {"status": "not_ready", "database": "unavailable"}
            if req_id is not None:
                payload["request_id"] = req_id
            return JSONResponse(status_code=503, content=payload)
        return JSONResponse(status_code=200, content={"status": "ready", "database": "ok"})

    @app.get("/version", tags=["system"])
    def version() -> dict[str, str]:
        """Return safe service identity and version metadata."""
        return {
            "name": effective_settings.app_name,
            "version": __version__,
            "environment": effective_settings.app_env.value,
        }

    return app
