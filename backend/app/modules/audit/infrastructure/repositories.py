from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.domain.entry import AuditEntry
from app.modules.audit.infrastructure.tables import AuditRow


class SqlAlchemyAuditRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def append(self, e: AuditEntry) -> None:
        self._s.add(AuditRow(actor_id=e.actor_id, action=e.action, target=e.target,
                             outcome=e.outcome, at=e.at))
        self._s.flush()

    def list(self) -> list[AuditEntry]:
        rows = self._s.scalars(select(AuditRow).order_by(AuditRow.id))
        return [AuditEntry(id=r.id, actor_id=r.actor_id, action=r.action, target=r.target,
                           outcome=r.outcome, at=r.at) for r in rows]


class InMemoryAuditRepository:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    def append(self, e: AuditEntry) -> None:
        self.entries.append(e)

    def list(self) -> list[AuditEntry]:
        return list(self.entries)
