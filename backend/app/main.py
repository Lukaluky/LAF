"""Backend API entry point: uvicorn app.main:app"""
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text

from app.modules.identity.application.service import IdentityService
from app.modules.identity.infrastructure.repositories import BcryptHasher, SqlAlchemyUserRepository
from app.modules.identity.infrastructure.throttle import InMemoryLoginThrottle
from app.modules.items.application.ports import PhotoStorage
from app.modules.items.infrastructure.photo_storage import InMemoryPhotoStorage, MinioPhotoStorage
from app.shared.config import Settings, get_settings
from app.shared.db import make_session_factory, session_scope
from app.shared.errors import (BusinessRuleViolation, DomainError, InvalidCredentials,
                               InvalidTransition, NotFound, PermissionDenied, TooManyAttempts)
from app.shared.observability import RequestContextMiddleware, configure_logging, request_id

log = logging.getLogger("laf.api")
_STATUS = {NotFound: 404, PermissionDenied: 403, InvalidTransition: 409,
           BusinessRuleViolation: 409, InvalidCredentials: 401, TooManyAttempts: 429}


def _photo_storage(s: Settings) -> PhotoStorage:
    if not s.s3_endpoint:
        log.warning("LAF_S3_ENDPOINT is not set: photos are kept in memory")
        return InMemoryPhotoStorage()
    storage = MinioPhotoStorage(s.s3_endpoint, s.s3_public_endpoint, s.s3_access_key,
                                s.s3_secret_key, s.s3_bucket)
    for attempt in range(1, 11):
        try:
            storage.ensure_bucket()
            break
        except Exception as e:
            log.warning("MinIO not ready (%s), retry %d", e, attempt)
            time.sleep(2)
    return storage


def create_app(database_url: str | None = None, photo_storage: PhotoStorage | None = None) -> FastAPI:
    settings = get_settings()
    settings.check_production_secrets()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.photo_storage = photo_storage or _photo_storage(settings)
        for session in session_scope(app.state.session_factory):
            IdentityService(SqlAlchemyUserRepository(session), BcryptHasher(),
                            app.state.login_throttle).ensure_staff(
                settings.staff_id, settings.staff_name, settings.staff_password)
        log.info("api started (%s)", settings.environment)
        yield

    app = FastAPI(
        title="Campus Lost-and-Found API (FoundIt)",
        version="1.0.0",
        description="Log in with `POST /auth/login` and press **Authorize** with the token.",
        lifespan=lifespan,
    )
    app.state.session_factory = make_session_factory(database_url or settings.database_url)
    app.state.login_throttle = InMemoryLoginThrottle(settings.login_max_failures, settings.login_window_seconds)
    app.add_middleware(RequestContextMiddleware)

    @app.exception_handler(DomainError)
    def _domain_error(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=_STATUS.get(type(exc), 400),
                            content={"error": type(exc).__name__, "detail": str(exc)})

    @app.exception_handler(Exception)
    def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error")
        return JSONResponse(status_code=500, content={"error": "InternalError",
                                                      "detail": "Unexpected error",
                                                      "request_id": request_id.get()})

    from app.modules.audit.api.router import router as audit_router
    from app.modules.claims.api.router import router as claims_router
    from app.modules.identity.api.router import router as identity_router
    from app.modules.items.api.router import router as items_router
    from app.modules.matching.api.router import router as matching_router
    from app.modules.reports.api.router import router as reports_router

    for router in (identity_router, items_router, claims_router, matching_router, audit_router, reports_router):
        app.include_router(router)

    @app.get("/health", tags=["system"], summary="Liveness: the process is running")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/ready", tags=["system"], summary="Readiness: the database answers")
    def ready() -> JSONResponse:
        try:
            with app.state.session_factory() as s:
                s.execute(text("SELECT 1"))
            return JSONResponse({"status": "ready", "database": "ok"})
        except Exception as e:
            log.error("readiness check failed: %s", e)
            return JSONResponse({"status": "unavailable", "database": "down"}, status_code=503)

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> PlainTextResponse:
        return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app


configure_logging("api", get_settings().log_level)
app = create_app()
