from datetime import datetime, timezone

from sqlalchemy import DateTime, String, exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker

from app.shared.db import Base


class ProcessedMessageRow(Base):
    __tablename__ = "processed_messages"

    message_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64))
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SqlAlchemyInbox:
    def __init__(self, factory: sessionmaker[Session]) -> None:
        self._factory = factory

    def seen(self, message_id: str) -> bool:
        with self._factory() as s:
            return s.scalar(select(exists().where(ProcessedMessageRow.message_id == message_id)))

    def mark(self, message_id: str, event_type: str) -> None:
        try:
            with self._factory() as s, s.begin():
                s.add(ProcessedMessageRow(message_id=message_id, event_type=event_type,
                                          processed_at=datetime.now(timezone.utc)))
        except IntegrityError:
            pass


class InMemoryInbox:
    def __init__(self) -> None:
        self.ids: set[str] = set()

    def seen(self, message_id: str) -> bool:
        return message_id in self.ids

    def mark(self, message_id: str, event_type: str) -> None:
        self.ids.add(message_id)
