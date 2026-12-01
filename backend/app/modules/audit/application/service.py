"""Append-only audit log (QA2). Public service used by other modules."""
import logging
from typing import Protocol

from app.modules.audit.domain.entry import AuditEntry
from app.shared.auth import CurrentUser
from app.shared.errors import PermissionDenied
from app.shared.observability import ACCESS_DENIED, log_event

log = logging.getLogger("laf.audit")


class AuditRepository(Protocol):
    def append(self, entry: AuditEntry) -> None: ...
    def list(self) -> list[AuditEntry]: ...


class AuditService:
    def __init__(self, repo: AuditRepository) -> None:
        self._repo = repo

    def record(self, actor_id: str, action: str, target: str, outcome: str) -> None:
        self._repo.append(AuditEntry(actor_id=actor_id, action=action, target=target, outcome=outcome))
        if outcome == "denied":
            ACCESS_DENIED.labels(action).inc()
            log_event(log, logging.WARNING, "access denied", actor=actor_id, action=action, target=target)

    def entries(self, user: CurrentUser) -> list[AuditEntry]:
        if not user.is_staff:
            self.record(user.id, "read_audit_log", "audit", "denied")
            raise PermissionDenied("Only staff can read the audit log")
        return self._repo.list()
