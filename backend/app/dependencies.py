"""Composition root: wires repositories and services for each request.

Tests can replace any of these with app.dependency_overrides.
"""
from collections.abc import Iterator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.modules.audit.application.service import AuditService
from app.modules.audit.infrastructure.repositories import SqlAlchemyAuditRepository
from app.modules.claims.application.service import ClaimService
from app.modules.claims.infrastructure.sqlalchemy_repository import SqlAlchemyClaimRepository
from app.modules.items.application.service import ItemService
from app.modules.items.infrastructure.sqlalchemy_repository import SqlAlchemyItemRepository
from app.modules.notifications.infrastructure.notifiers import OutboxNotifier
from app.shared.db import session_scope


def get_session(request: Request) -> Iterator[Session]:
    yield from session_scope(request.app.state.session_factory)


def get_item_service(session: Session = Depends(get_session)) -> ItemService:
    return ItemService(SqlAlchemyItemRepository(session))


def get_audit_service(session: Session = Depends(get_session)) -> AuditService:
    return AuditService(SqlAlchemyAuditRepository(session))


def get_claim_service(session: Session = Depends(get_session)) -> ClaimService:
    return ClaimService(
        claims=SqlAlchemyClaimRepository(session),
        items=ItemService(SqlAlchemyItemRepository(session)),
        audit=AuditService(SqlAlchemyAuditRepository(session)),
        notifier=OutboxNotifier(session),
    )
