"""Outbox relay and notification consumer, with fakes instead of RabbitMQ and SMTP."""
import json

from app.modules.items.infrastructure.photo_storage import InMemoryPhotoStorage
from app.shared.config import Settings
from app.shared.db import make_session_factory
from app.shared.events import ITEM_OWNER_IDENTIFIED, OutboxPublisher, OutboxRow
from app.worker.notifier import handle
from app.worker.relay import relay_once

PAYLOAD = {"item_id": "abc", "title": "Student card", "location_found": "Block F",
           "found_on": "2026-11-20", "owner_student_id": "220107143"}


class FakeRabbit:
    def __init__(self) -> None:
        self.messages: list[tuple[str, dict]] = []

    def publish(self, routing_key: str, body: bytes, message_id: str) -> None:
        self.messages.append((routing_key, json.loads(body)))


class FakeMailer:
    def __init__(self) -> None:
        self.sent = []

    def send(self, email) -> None:
        self.sent.append(email)


def test_relay_publishes_each_outbox_row_once():
    factory = make_session_factory("sqlite://")
    with factory() as s, s.begin():
        OutboxPublisher(s).publish(ITEM_OWNER_IDENTIFIED, PAYLOAD)

    rabbit = FakeRabbit()
    assert relay_once(factory, rabbit) == 1
    assert relay_once(factory, rabbit) == 0
    assert rabbit.messages == [(ITEM_OWNER_IDENTIFIED, {"type": ITEM_OWNER_IDENTIFIED, "payload": PAYLOAD})]
    with factory() as s:
        assert s.query(OutboxRow).one().published_at is not None


def test_owner_gets_email_at_student_address():
    mailer = FakeMailer()
    body = json.dumps({"type": ITEM_OWNER_IDENTIFIED, "payload": PAYLOAD}).encode()
    email = handle(body, mailer, Settings(public_url="http://localhost:8080"))

    assert mailer.sent == [email]
    assert email.to == "220107143@stu.sdu.edu.kz"
    assert "Student card" in email.subject
    assert "http://localhost:8080/items/abc" in email.body


def test_unknown_event_is_ignored():
    mailer = FakeMailer()
    assert handle(json.dumps({"type": "item.unknown", "payload": {}}).encode(), mailer, Settings()) is None
    assert mailer.sent == []


def test_in_memory_storage_returns_data_url():
    storage = InMemoryPhotoStorage()
    storage.put("k", b"abc", "image/png")
    assert storage.url("k") == "data:image/png;base64,YWJj"
