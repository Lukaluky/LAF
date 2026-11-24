"""RabbitMQ topology (ADR-003): topic exchange laf.events -> queue notifications.email.
Messages that fail go to the dead-letter queue notifications.email.dlq."""
import logging
import time

import pika

log = logging.getLogger(__name__)

NOTIFICATIONS_QUEUE = "notifications.email"
DEAD_LETTER_EXCHANGE = "laf.dlx"
DEAD_LETTER_QUEUE = "notifications.email.dlq"
NOTIFICATION_KEYS = ("item.#", "claim.#")


def connect(url: str, attempts: int = 30) -> pika.BlockingConnection:
    params = pika.URLParameters(url)
    for attempt in range(1, attempts + 1):
        try:
            return pika.BlockingConnection(params)
        except pika.exceptions.AMQPConnectionError:
            log.warning("RabbitMQ not ready, retry %d/%d", attempt, attempts)
            time.sleep(2)
    raise RuntimeError("Cannot connect to RabbitMQ")


def declare_topology(channel, exchange: str) -> None:
    channel.exchange_declare(exchange, exchange_type="topic", durable=True)
    channel.exchange_declare(DEAD_LETTER_EXCHANGE, exchange_type="fanout", durable=True)
    channel.queue_declare(DEAD_LETTER_QUEUE, durable=True)
    channel.queue_bind(DEAD_LETTER_QUEUE, DEAD_LETTER_EXCHANGE)
    channel.queue_declare(NOTIFICATIONS_QUEUE, durable=True,
                          arguments={"x-dead-letter-exchange": DEAD_LETTER_EXCHANGE})
    for key in NOTIFICATION_KEYS:
        channel.queue_bind(NOTIFICATIONS_QUEUE, exchange, routing_key=key)
