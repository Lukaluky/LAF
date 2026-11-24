"""Backend API entry point: uvicorn app.main:app --reload"""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.shared.config import Settings
from app.shared.db import make_session_factory
from app.shared.errors import (BusinessRuleViolation, DomainError, InvalidTransition, NotFound,
                               PermissionDenied)

_STATUS = {NotFound: 404, PermissionDenied: 403, InvalidTransition: 409, BusinessRuleViolation: 409}


def create_app(database_url: str | None = None) -> FastAPI:
    app = FastAPI(
        title="Campus Lost-and-Found API (FoundIt)",
        version="0.3.0",
        description=(
            "Milestone 3 prototype. Flow: report a found item → owner claims it → "
            "staff approves the claim and records the handover.\n\n"
            "Auth is an SSO stub: send `X-User-Id` and `X-User-Role` (owner | staff | admin)."
        ),
    )
    app.state.session_factory = make_session_factory(database_url or Settings().database_url)

    @app.exception_handler(DomainError)
    def _domain_error(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=_STATUS.get(type(exc), 400),
                            content={"error": type(exc).__name__, "detail": str(exc)})

    from app.modules.audit.api.router import router as audit_router
    from app.modules.claims.api.router import router as claims_router
    from app.modules.items.api.router import router as items_router
    from app.modules.reports.api.router import router as reports_router

    app.include_router(items_router)
    app.include_router(claims_router)
    app.include_router(audit_router)
    app.include_router(reports_router)

    @app.get("/health", tags=["system"])
    def health() -> dict:
        return {"status": "ok"}

    return app


app = create_app()
