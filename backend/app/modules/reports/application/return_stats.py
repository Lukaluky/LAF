"""Consumer of ItemReturned: keeps the "items returned per category" statistic (FR7).

Duplicate delivery: the same event may arrive twice (retry, double publish).
The handler remembers every processed event_id and skips one it has already
seen, so the counter is increased exactly once per event (idempotent consumer).
In the database, processed_events.event_id is the primary key, so a second
insert of the same id would also fail as a backstop.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from app.modules.items.domain.events import ItemReturned
from app.shared.auth import CurrentUser
from app.shared.errors import PermissionDenied

CONSUMER_NAME = "return_statistics"


@dataclass
class CategoryReturnStat:
    category: str
    returned_count: int
    last_returned_at: datetime


class ReturnStatsRepository(Protocol):
    def is_processed(self, event_id: str) -> bool: ...
    def mark_processed(self, event_id: str, consumer: str) -> None: ...
    def increment(self, category: str, at: datetime) -> None: ...
    def list(self) -> list[CategoryReturnStat]: ...


class ReturnStatisticsHandler:
    def __init__(self, repo: ReturnStatsRepository) -> None:
        self._repo = repo

    def handle(self, event: ItemReturned) -> None:
        if self._repo.is_processed(event.event_id):
            return  # already counted: a duplicate delivery must not change the statistic
        self._repo.increment(event.category, event.occurred_at)
        self._repo.mark_processed(event.event_id, CONSUMER_NAME)

    def statistics(self, user: CurrentUser) -> list[CategoryReturnStat]:
        if not user.is_staff:
            raise PermissionDenied("Only staff can read return statistics")
        return self._repo.list()
