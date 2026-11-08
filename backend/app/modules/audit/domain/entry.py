from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class AuditEntry:
    actor_id: str
    action: str
    target: str
    outcome: str  # "allowed" | "denied"
    at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    id: int | None = None
