"""Domain events and the transactional outbox (ADR-003).

Modules publish events through EventPublisher. The API implementation writes them to the
outbox table in the same transaction as the business change; the outbox relay then
forwards them to RabbitMQ.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Protocol

from sqlalchemy import JSON, DateTime, Integer, String
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.shared.db import Base
from app.shared.observability import EVENTS_WRITTEN

ITEM_REPORTED = "item.reported"
ITEM_OWNER_IDENTIFIED = "item.owner_identified"
CLAIM_SUBMITTED = "claim.submitted"
CLAIM_APPROVED = "claim.approved"
CLAIM_REJECTED = "claim.rejected"


class EventPublisher(Protocol):
    def publish(self, event_type: str, payload: dict[str, Any]) -> None: ...


class OutboxRow(Base):
    __tablename__ = "outbox"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True,
                                                          index=True)


class OutboxPublisher:
    def __init__(self, session: Session) -> None:
        self._s = session

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        self._s.add(OutboxRow(event_type=event_type, payload=payload,
                              created_at=datetime.now(timezone.utc)))
        EVENTS_WRITTEN.labels(event_type).inc()


@dataclass
class RecordedEvent:
    type: str
    payload: dict[str, Any]


@dataclass
class FakePublisher:
    events: list[RecordedEvent] = field(default_factory=list)

    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        self.events.append(RecordedEvent(event_type, payload))

    @property
    def types(self) -> list[str]:
        return [e.type for e in self.events]
