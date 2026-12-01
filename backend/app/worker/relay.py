"""Outbox relay: moves events from the outbox table to RabbitMQ.

    python -m app.worker.relay

A row is marked published only after the broker confirmed the message, in the same DB
transaction. If anything fails the transaction rolls back and the rows are retried, so a
message can be published twice but never lost; the consumer deduplicates by message_id.
"""
import json
import logging
import time
from datetime import datetime, timezone
from typing import Protocol

import pika
from prometheus_client import start_http_server
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.shared.broker import connect, declare_topology
from app.shared.config import get_settings
from app.shared.db import make_session_factory
from app.shared.events import OutboxRow
from app.shared.observability import EVENTS_PUBLISHED, OUTBOX_BACKLOG, configure_logging

log = logging.getLogger("laf.relay")


class Publisher(Protocol):
    def publish(self, routing_key: str, body: bytes, message_id: str) -> None: ...


class RabbitPublisher:
    def __init__(self, url: str, exchange: str, retry_delay_ms: int) -> None:
        self._connection = connect(url)
        self._channel = self._connection.channel()
        declare_topology(self._channel, exchange, retry_delay_ms)
        self._channel.confirm_delivery()
        self._exchange = exchange

    def publish(self, routing_key: str, body: bytes, message_id: str) -> None:
        self._channel.basic_publish(
            self._exchange, routing_key, body,
            pika.BasicProperties(content_type="application/json", delivery_mode=2, message_id=message_id),
        )

    def idle(self, seconds: float) -> None:
        self._connection.process_data_events(time_limit=seconds)

    def close(self) -> None:
        if self._connection.is_open:
            self._connection.close()


def relay_once(factory: sessionmaker[Session], publisher: Publisher, batch: int = 100) -> int:
    with factory() as session, session.begin():
        rows = session.scalars(
            select(OutboxRow).where(OutboxRow.published_at.is_(None)).order_by(OutboxRow.id)
            .limit(batch).with_for_update(skip_locked=True)
        ).all()
        for row in rows:
            body = json.dumps({"id": row.id, "type": row.event_type, "payload": row.payload}).encode()
            publisher.publish(row.event_type, body, f"outbox-{row.id}")
            row.published_at = datetime.now(timezone.utc)
            EVENTS_PUBLISHED.labels(row.event_type).inc()
            log.info("published outbox-%d %s", row.id, row.event_type)
        OUTBOX_BACKLOG.set(session.scalar(
            select(func.count()).select_from(OutboxRow).where(OutboxRow.published_at.is_(None))))
        return len(rows)


def run(factory: sessionmaker[Session], publisher: RabbitPublisher, poll_seconds: float) -> None:
    while True:
        try:
            if relay_once(factory, publisher) == 0:
                publisher.idle(poll_seconds)
        except OperationalError as e:
            log.warning("database unavailable (%s), retrying", e.orig)
            time.sleep(3)


def main() -> None:
    s = get_settings()
    configure_logging("relay", s.log_level)
    start_http_server(s.metrics_port)
    factory = make_session_factory(s.database_url)
    while True:
        publisher = RabbitPublisher(s.rabbitmq_url, s.events_exchange, s.retry_delay_ms)
        log.info("outbox relay started")
        try:
            run(factory, publisher, s.relay_poll_seconds)
        except pika.exceptions.AMQPError as e:
            log.warning("lost connection to RabbitMQ (%r), reconnecting", e)
            publisher.close()
            time.sleep(3)


if __name__ == "__main__":
    main()
