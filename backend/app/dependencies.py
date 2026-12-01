"""Composition root: wires repositories and services per request.

Tests can replace any of these with app.dependency_overrides.
"""
from collections.abc import Iterator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.modules.audit.application.service import AuditService
from app.modules.audit.infrastructure.repositories import SqlAlchemyAuditRepository
from app.modules.claims.application.service import ClaimService
from app.modules.claims.infrastructure.sqlalchemy_repository import SqlAlchemyClaimRepository
from app.modules.identity.application.service import IdentityService
from app.modules.identity.infrastructure.repositories import BcryptHasher, SqlAlchemyUserRepository
from app.modules.items.application.service import ItemService
from app.modules.items.infrastructure.sqlalchemy_repository import SqlAlchemyItemRepository
from app.modules.reports.application.service import ReportService
from app.modules.matching.application.service import MatchingService
from app.shared.db import session_scope
from app.shared.events import OutboxPublisher


def get_session(request: Request) -> Iterator[Session]:
    yield from session_scope(request.app.state.session_factory)


# scope="function": commit before the response is sent, so the client can read its own writes at once.
SessionDep = Depends(get_session, scope="function")


def get_audit_service(session: Session = SessionDep) -> AuditService:
    return AuditService(SqlAlchemyAuditRepository(session))


def get_item_service(request: Request, session: Session = SessionDep) -> ItemService:
    return ItemService(SqlAlchemyItemRepository(session), OutboxPublisher(session),
                       AuditService(SqlAlchemyAuditRepository(session)),
                       request.app.state.photo_storage)


def get_claim_service(session: Session = SessionDep,
                      items: ItemService = Depends(get_item_service)) -> ClaimService:
    return ClaimService(SqlAlchemyClaimRepository(session), items,
                        AuditService(SqlAlchemyAuditRepository(session)), OutboxPublisher(session))


def get_matching_service(items: ItemService = Depends(get_item_service)) -> MatchingService:
    return MatchingService(items)


def get_identity_service(request: Request, session: Session = SessionDep) -> IdentityService:
    return IdentityService(SqlAlchemyUserRepository(session), BcryptHasher(), request.app.state.login_throttle)


def get_report_service(session: Session = SessionDep,
                       items: ItemService = Depends(get_item_service)) -> ReportService:
    return ReportService(items, AuditService(SqlAlchemyAuditRepository(session)))
