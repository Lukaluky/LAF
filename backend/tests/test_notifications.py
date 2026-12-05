"""Outbox relay and notification handler, with fakes instead of RabbitMQ and SMTP."""
import json

import pytest

from app.modules.notifications.application.handler import NotificationHandler, Outcome
from app.modules.notifications.domain.email import PermanentDeliveryError, TemporaryDeliveryError
from app.modules.notifications.infrastructure.inbox import InMemoryInbox, SqlAlchemyInbox
from app.shared.config import Settings
from app.shared.db import make_session_factory
from app.shared.events import ITEM_OWNER_IDENTIFIED, ITEM_REPORTED, OutboxPublisher, OutboxRow
from app.worker.relay import relay_once

PAYLOAD = {"item_id": "abc", "title": "Student card", "location_found": "Block F",
           "found_on": "2026-11-20", "owner_student_id": "220107143"}
BODY = json.dumps({"type": ITEM_OWNER_IDENTIFIED, "payload": PAYLOAD}).encode()
SETTINGS = Settings(public_url="http://localhost:8080", max_retries=3)


class FakeRabbit:
    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.messages: list[tuple[str, str, dict]] = []

    def publish(self, routing_key: str, body: bytes, message_id: str) -> None:
        if self.fail:
            raise ConnectionError("broker down")
        self.messages.append((routing_key, message_id, json.loads(body)))


class FakeMailer:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.sent = []

    def send(self, email) -> None:
        if self.error:
            raise self.error
        self.sent.append(email)


@pytest.fixture
def factory():
    f = make_session_factory("sqlite://")
    with f() as s, s.begin():
        OutboxPublisher(s).publish(ITEM_OWNER_IDENTIFIED, PAYLOAD)
    return f


def test_relay_publishes_each_outbox_row_once(factory):
    rabbit = FakeRabbit()
    assert relay_once(factory, rabbit) == 1
    assert relay_once(factory, rabbit) == 0
    [(key, message_id, body)] = rabbit.messages
    assert key == ITEM_OWNER_IDENTIFIED and message_id.startswith("outbox-") and body["payload"] == PAYLOAD


def test_relay_keeps_row_when_broker_fails(factory):
    with pytest.raises(ConnectionError):
        relay_once(factory, FakeRabbit(fail=True))
    with factory() as s:
        assert s.query(OutboxRow).one().published_at is None
    assert relay_once(factory, FakeRabbit()) == 1


def test_owner_gets_email_at_student_address():
    mailer = FakeMailer()
    assert NotificationHandler(InMemoryInbox(), mailer, SETTINGS).handle("m1", BODY, 0) is Outcome.SENT
    [email] = mailer.sent
    assert email.to == "220107143@stu.sdu.edu.kz"
    assert "Student card" in email.subject and "http://localhost:8080/items/abc" in email.body


def test_duplicate_message_sends_one_email():
    mailer = FakeMailer()
    handler = NotificationHandler(SqlAlchemyInbox(make_session_factory("sqlite://")), mailer, SETTINGS)
    assert handler.handle("outbox-1", BODY, 0) is Outcome.SENT
    assert handler.handle("outbox-1", BODY, 0) is Outcome.DUPLICATE
    assert len(mailer.sent) == 1


def test_temporary_failure_is_retried_until_limit_then_dead():
    inbox = InMemoryInbox()
    handler = NotificationHandler(inbox, FakeMailer(TemporaryDeliveryError("smtp down")), SETTINGS)
    assert [handler.handle("m1", BODY, a) for a in range(4)] == [Outcome.RETRY] * 3 + [Outcome.DEAD]
    assert inbox.ids == set()


def test_retry_succeeds_after_server_recovers():
    inbox, mailer = InMemoryInbox(), FakeMailer(TemporaryDeliveryError("smtp down"))
    handler = NotificationHandler(inbox, mailer, SETTINGS)
    assert handler.handle("m1", BODY, 0) is Outcome.RETRY
    mailer.error = None
    assert handler.handle("m1", BODY, 1) is Outcome.SENT
    assert handler.handle("m1", BODY, 2) is Outcome.DUPLICATE


@pytest.mark.parametrize("body,mailer,expected", [
    (b"not json", FakeMailer(), Outcome.DEAD),
    (json.dumps({"type": ITEM_OWNER_IDENTIFIED, "payload": {}}).encode(), FakeMailer(), Outcome.DEAD),
    (BODY, FakeMailer(PermanentDeliveryError("no such user")), Outcome.DEAD),
    (json.dumps({"type": "item.unknown", "payload": {}}).encode(), FakeMailer(), Outcome.IGNORED),
])
def test_bad_messages_are_not_retried(body, mailer, expected):
    assert NotificationHandler(InMemoryInbox(), mailer, SETTINGS).handle("m1", body, 0) is expected
    assert mailer.sent == []


@pytest.mark.parametrize("is_staff,expected", [
    (False, "220107137@stu.sdu.edu.kz"),
    (True, SETTINGS.staff_email),
])
def test_finder_gets_confirmation_email(is_staff, expected):
    payload = {"item_id": "abc", "title": "Student card", "finder_id": "220107137",
               "finder_is_staff": is_staff}
    body = json.dumps({"type": ITEM_REPORTED, "payload": payload}).encode()
    mailer = FakeMailer()
    assert NotificationHandler(InMemoryInbox(), mailer, SETTINGS).handle("m1", body, 0) is Outcome.SENT
    [email] = mailer.sent
    assert email.to == expected and "Student card" in email.subject
