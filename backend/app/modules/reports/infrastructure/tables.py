from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.db import Base


class ReturnStatRow(Base):
    """Read model updated by the ItemReturned consumer: one row per category."""

    __tablename__ = "return_stats"

    category: Mapped[str] = mapped_column(String(60), primary_key=True)
    returned_count: Mapped[int] = mapped_column(Integer, default=0)
    last_returned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ProcessedEventRow(Base):
    """Idempotency record: the primary key makes the same event_id impossible to store twice."""

    __tablename__ = "processed_events"

    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    consumer: Mapped[str] = mapped_column(String(40))
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
