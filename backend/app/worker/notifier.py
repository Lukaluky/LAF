"""Notification consumer: reads events from RabbitMQ and sends emails.

    python -m app.worker.notifier

Every message is acked only after its outcome is settled: sent, duplicate, moved to the retry
queue (delayed redelivery) or moved to the dead-letter queue.
"""
import hashlib
import logging
import time

import pika
from prometheus_client import start_http_server

from app.modules.notifications.application.handler import NotificationHandler, Outcome
from app.modules.notifications.infrastructure.inbox import SqlAlchemyInbox
from app.modules.notifications.infrastructure.smtp_mailer import SmtpMailer
from app.shared.broker import (DEAD_LETTER_QUEUE, NOTIFICATIONS_QUEUE, RETRY_QUEUE, connect,
                               declare_topology)
from app.shared.config import get_settings
from app.shared.db import make_session_factory
from app.shared.observability import NOTIFICATIONS, configure_logging

log = logging.getLogger("laf.notifier")
ATTEMPT_HEADER = "x-attempt"


def _forward(ch, queue: str, body: bytes, props, message_id: str, attempt: int, routing_key: str) -> None:
    headers = dict(props.headers or {})
    headers[ATTEMPT_HEADER] = attempt
    headers.setdefault("x-original-routing-key", routing_key)
    ch.basic_publish("", queue, body, pika.BasicProperties(
        content_type=props.content_type, delivery_mode=2, message_id=message_id, headers=headers))


def consume(handler: NotificationHandler, url: str, exchange: str, retry_delay_ms: int) -> None:
    connection = connect(url)
    ch = connection.channel()
    declare_topology(ch, exchange, retry_delay_ms)
    ch.confirm_delivery()
    ch.basic_qos(prefetch_count=10)

    def on_message(ch, method, props, body):
        attempt = int((props.headers or {}).get(ATTEMPT_HEADER, 0))
        message_id = props.message_id or hashlib.sha256(body).hexdigest()
        try:
            outcome = handler.handle(message_id, body, attempt)
        except Exception:
            log.exception("message %s: unexpected error", message_id)
            outcome = Outcome.RETRY
        if outcome is Outcome.RETRY:
            _forward(ch, RETRY_QUEUE, body, props, message_id, attempt + 1, method.routing_key)
        elif outcome is Outcome.DEAD:
            _forward(ch, DEAD_LETTER_QUEUE, body, props, message_id, attempt, method.routing_key)
        ch.basic_ack(method.delivery_tag)
        NOTIFICATIONS.labels(outcome.value).inc()
        log.info("message %s attempt %d: %s", message_id, attempt, outcome.value)

    ch.basic_consume(NOTIFICATIONS_QUEUE, on_message)
    log.info("notifier started")
    try:
        ch.start_consuming()
    finally:
        if connection.is_open:
            connection.close()


def main() -> None:
    s = get_settings()
    configure_logging("notifier", s.log_level)
    start_http_server(s.metrics_port)
    handler = NotificationHandler(SqlAlchemyInbox(make_session_factory(s.database_url)), SmtpMailer(s), s)
    while True:
        try:
            consume(handler, s.rabbitmq_url, s.events_exchange, s.retry_delay_ms)
        except pika.exceptions.AMQPError as e:
            log.warning("lost connection to RabbitMQ (%r), reconnecting", e)
            time.sleep(3)


if __name__ == "__main__":
    main()
