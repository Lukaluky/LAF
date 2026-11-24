from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.reports.application.return_stats import CategoryReturnStat
from app.modules.reports.infrastructure.tables import ProcessedEventRow, ReturnStatRow


class SqlAlchemyReturnStatsRepository:
    """Uses the request session, so the statistic, the processed-event row and the
    claim approval are committed (or rolled back) together in one transaction."""

    def __init__(self, session: Session) -> None:
        self._s = session

    def is_processed(self, event_id: str) -> bool:
        return self._s.get(ProcessedEventRow, event_id) is not None

    def mark_processed(self, event_id: str, consumer: str) -> None:
        self._s.add(ProcessedEventRow(event_id=event_id, consumer=consumer,
                                      processed_at=datetime.now(timezone.utc)))
        self._s.flush()

    def increment(self, category: str, at: datetime) -> None:
        row = self._s.get(ReturnStatRow, category)
        if row is None:
            self._s.add(ReturnStatRow(category=category, returned_count=1, last_returned_at=at))
        else:
            row.returned_count += 1
            row.last_returned_at = at
        self._s.flush()

    def list(self) -> list[CategoryReturnStat]:
        rows = self._s.scalars(select(ReturnStatRow).order_by(ReturnStatRow.category))
        return [CategoryReturnStat(r.category, r.returned_count, r.last_returned_at) for r in rows]


class InMemoryReturnStatsRepository:
    def __init__(self) -> None:
        self.stats: dict[str, CategoryReturnStat] = {}
        self.processed: set[str] = set()

    def is_processed(self, event_id: str) -> bool:
        return event_id in self.processed

    def mark_processed(self, event_id: str, consumer: str) -> None:
        self.processed.add(event_id)

    def increment(self, category: str, at: datetime) -> None:
        stat = self.stats.get(category)
        if stat is None:
            self.stats[category] = CategoryReturnStat(category, 1, at)
        else:
            stat.returned_count += 1
            stat.last_returned_at = at

    def list(self) -> list[CategoryReturnStat]:
        return [self.stats[c] for c in sorted(self.stats)]
