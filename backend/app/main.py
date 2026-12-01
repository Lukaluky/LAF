"""Backend API entry point: uvicorn app.main:app --reload"""
import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.modules.identity.application.service import IdentityService
from app.modules.identity.infrastructure.repositories import BcryptHasher, SqlAlchemyUserRepository
from app.modules.items.application.ports import PhotoStorage
from app.modules.items.infrastructure.photo_storage import InMemoryPhotoStorage, MinioPhotoStorage
from app.shared.config import Settings, get_settings
from app.shared.db import make_session_factory, session_scope
from app.shared.errors import (BusinessRuleViolation, DomainError, InvalidCredentials,
                               InvalidTransition, NotFound, PermissionDenied)

log = logging.getLogger("laf")
_STATUS = {NotFound: 404, PermissionDenied: 403, InvalidTransition: 409,
           BusinessRuleViolation: 409, InvalidCredentials: 401}


def _photo_storage(s: Settings) -> PhotoStorage:
    if not s.s3_endpoint:
        log.warning("LAF_S3_ENDPOINT is not set: photos are kept in memory")
        return InMemoryPhotoStorage()
    storage = MinioPhotoStorage(s.s3_endpoint, s.s3_public_endpoint, s.s3_access_key,
                                s.s3_secret_key, s.s3_bucket)
    for attempt in range(10):
        try:
            storage.ensure_bucket()
            break
        except Exception as e:
            log.warning("MinIO not ready (%s), retry %d", e, attempt + 1)
            time.sleep(2)
    return storage


def create_app(database_url: str | None = None, photo_storage: PhotoStorage | None = None) -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.photo_storage = photo_storage or _photo_storage(settings)
        for session in session_scope(app.state.session_factory):
            IdentityService(SqlAlchemyUserRepository(session), BcryptHasher()).ensure_staff(
                settings.staff_id, settings.staff_name, settings.staff_password)
        yield

    app = FastAPI(
        title="Campus Lost-and-Found API (FoundIt)",
        version="0.4.0",
        description="Log in with `POST /auth/login` and press **Authorize** with the token.",
        lifespan=lifespan,
    )
    app.state.session_factory = make_session_factory(database_url or settings.database_url)

    @app.exception_handler(DomainError)
    def _domain_error(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=_STATUS.get(type(exc), 400),
                            content={"error": type(exc).__name__, "detail": str(exc)})

    from app.modules.audit.api.router import router as audit_router
    from app.modules.claims.api.router import router as claims_router
    from app.modules.identity.api.router import router as identity_router
    from app.modules.items.api.router import router as items_router
    from app.modules.reports.api.router import router as reports_router
    from app.modules.matching.api.router import router as matching_router

    app.include_router(identity_router)
    app.include_router(items_router)
    app.include_router(claims_router)
    app.include_router(matching_router)
    app.include_router(audit_router)
    app.include_router(reports_router)

    @app.get("/health", tags=["system"])
    def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
