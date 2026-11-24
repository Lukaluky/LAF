"""Decides what happens to one message from RabbitMQ (ADR-003).

Delivery is at-least-once: the relay may publish an event twice and RabbitMQ may redeliver it.
The inbox remembers processed message ids, so each event produces at most one email.
"""
import json
import logging
from enum import Enum
from typing import Protocol

from app.modules.notifications.application.emails import build_email
from app.modules.notifications.domain.email import Email, PermanentDeliveryError, TemporaryDeliveryError
from app.shared.config import Settings

log = logging.getLogger("laf.notifications")


class Outcome(str, Enum):
    SENT = "sent"
    DUPLICATE = "duplicate"
    IGNORED = "ignored"
    RETRY = "retry"
    DEAD = "dead"


class Mailer(Protocol):
    def send(self, email: Email) -> None: ...


class Inbox(Protocol):
    def seen(self, message_id: str) -> bool: ...
    def mark(self, message_id: str, event_type: str) -> None: ...


class NotificationHandler:
    def __init__(self, inbox: Inbox, mailer: Mailer, settings: Settings) -> None:
        self._inbox = inbox
        self._mailer = mailer
        self._s = settings

    def handle(self, message_id: str, body: bytes, attempt: int) -> Outcome:
        if self._inbox.seen(message_id):
            return Outcome.DUPLICATE
        try:
            event = json.loads(body)
            event_type = event["type"]
            email = build_email(event_type, event["payload"], self._s)
        except (ValueError, KeyError, TypeError) as e:
            log.error("message %s is malformed: %r", message_id, e)
            return Outcome.DEAD
        if email is None:
            self._inbox.mark(message_id, event_type)
            return Outcome.IGNORED
        try:
            self._mailer.send(email)
        except PermanentDeliveryError as e:
            log.error("message %s rejected by mail server: %s", message_id, e)
            return Outcome.DEAD
        except TemporaryDeliveryError as e:
            log.warning("message %s attempt %d failed: %s", message_id, attempt, e)
            return Outcome.RETRY if attempt < self._s.max_retries else Outcome.DEAD
        self._inbox.mark(message_id, event_type)
        log.info("message %s %s -> %s", message_id, event_type, email.to)
        return Outcome.SENT
