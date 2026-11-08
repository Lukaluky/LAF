from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.modules.notifications.infrastructure.tables import NotificationOutboxRow


class OutboxNotifier:
    """Writes the notification to the outbox table in the same transaction (no network call)."""

    def __init__(self, session: Session) -> None:
        self._s = session

    def send(self, recipient_id: str, subject: str, body: str) -> None:
        self._s.add(NotificationOutboxRow(recipient_id=recipient_id, subject=subject, body=body,
                                          sent=False, created_at=datetime.now(timezone.utc)))


@dataclass
class SentMessage:
    recipient_id: str
    subject: str
    body: str


class FakeNotifier:
    """Test double: records messages instead of sending them."""

    def __init__(self) -> None:
        self.sent: list[SentMessage] = []

    def send(self, recipient_id: str, subject: str, body: str) -> None:
        self.sent.append(SentMessage(recipient_id, subject, body))
