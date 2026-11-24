"""Outbox relay: moves events from the outbox table to RabbitMQ.

    python -m app.worker.relay
"""
import json
import logging
import time
from datetime import datetime, timezone
from typing import Protocol

import pika
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.shared.broker import connect, declare_topology
from app.shared.config import get_settings
from app.shared.db import make_session_factory
from app.shared.events import OutboxRow

log = logging.getLogger("laf.relay")


class Publisher(Protocol):
    def publish(self, routing_key: str, body: bytes, message_id: str) -> None: ...


class RabbitPublisher:
    def __init__(self, url: str, exchange: str) -> None:
        self._connection = connect(url)
        self._channel = self._connection.channel()
        declare_topology(self._channel, exchange)
        self._channel.confirm_delivery()
        self._exchange = exchange

    def publish(self, routing_key: str, body: bytes, message_id: str) -> None:
        self._channel.basic_publish(
            self._exchange, routing_key, body,
            pika.BasicProperties(content_type="application/json", delivery_mode=2, message_id=message_id),
        )

    def idle(self) -> None:
        self._connection.process_data_events(time_limit=1)


def relay_once(factory: sessionmaker[Session], publisher: Publisher, batch: int = 100) -> int:
    with factory() as session, session.begin():
        rows = session.scalars(
            select(OutboxRow).where(OutboxRow.published_at.is_(None)).order_by(OutboxRow.id)
            .limit(batch).with_for_update(skip_locked=True)
        ).all()
        for row in rows:
            body = json.dumps({"type": row.event_type, "payload": row.payload}).encode()
            publisher.publish(row.event_type, body, str(row.id))
            row.published_at = datetime.now(timezone.utc)
            log.info("published #%d %s", row.id, row.event_type)
        return len(rows)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    s = get_settings()
    factory = make_session_factory(s.database_url)
    publisher = RabbitPublisher(s.rabbitmq_url, s.events_exchange)
    log.info("outbox relay started")
    while True:
        if relay_once(factory, publisher) == 0:
            publisher.idle()


if __name__ == "__main__":
    main()
