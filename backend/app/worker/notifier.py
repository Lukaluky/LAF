"""Notification consumer: reads events from RabbitMQ and sends emails.

    python -m app.worker.notifier
"""
import json
import logging
from typing import Protocol

from app.modules.notifications.application.emails import build_email
from app.modules.notifications.domain.email import Email
from app.modules.notifications.infrastructure.smtp_mailer import SmtpMailer
from app.shared.broker import NOTIFICATIONS_QUEUE, connect, declare_topology
from app.shared.config import Settings, get_settings

log = logging.getLogger("laf.notifier")


class Mailer(Protocol):
    def send(self, email: Email) -> None: ...


def handle(body: bytes, mailer: Mailer, s: Settings) -> Email | None:
    event = json.loads(body)
    email = build_email(event["type"], event["payload"], s)
    if email:
        mailer.send(email)
    return email


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    s = get_settings()
    mailer = SmtpMailer(s)
    channel = connect(s.rabbitmq_url).channel()
    declare_topology(channel, s.events_exchange)
    channel.basic_qos(prefetch_count=10)

    def on_message(ch, method, props, body):
        try:
            email = handle(body, mailer, s)
            log.info("%s -> %s", method.routing_key, email.to if email else "skipped")
            ch.basic_ack(method.delivery_tag)
        except Exception:
            log.exception("message %s failed, moved to DLQ", props.message_id)
            ch.basic_nack(method.delivery_tag, requeue=False)

    channel.basic_consume(NOTIFICATIONS_QUEUE, on_message)
    log.info("notifier started")
    channel.start_consuming()


if __name__ == "__main__":
    main()
