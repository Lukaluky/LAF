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
from app.modules.items.domain.events import ItemReturned
from app.modules.notifications.infrastructure.notifiers import OutboxNotifier
from app.modules.reports.application.return_stats import ReturnStatisticsHandler
from app.modules.reports.infrastructure.repositories import SqlAlchemyReturnStatsRepository
from app.shared.db import session_scope
from app.shared.events import EventBus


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
        events=get_event_bus(session),
    )


def get_return_statistics(session: Session = Depends(get_session)) -> ReturnStatisticsHandler:
    return ReturnStatisticsHandler(SqlAlchemyReturnStatsRepository(session))


def get_event_bus(session: Session) -> EventBus:
    """Subscribes consumers to events. Handlers share the request transaction."""
    bus = EventBus()
    bus.subscribe(ItemReturned, ReturnStatisticsHandler(SqlAlchemyReturnStatsRepository(session)).handle)
    return bus
