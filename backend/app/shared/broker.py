"""RabbitMQ topology (ADR-003).

    laf.events (topic) --item.# / claim.#--> notifications.email
    notifications.email.retry  (TTL, then dead-lettered back to notifications.email)
    notifications.email.dlq    (messages that failed for good, inspected by hand)
"""
import logging
import time

import pika

log = logging.getLogger(__name__)

NOTIFICATIONS_QUEUE = "notifications.email"
RETRY_QUEUE = "notifications.email.retry"
DEAD_LETTER_QUEUE = "notifications.email.dlq"
NOTIFICATION_KEYS = ("item.#", "claim.#")


def connect(url: str) -> pika.BlockingConnection:
    params = pika.URLParameters(url)
    delay = 1
    while True:
        try:
            return pika.BlockingConnection(params)
        except pika.exceptions.AMQPConnectionError as e:
            log.warning("RabbitMQ not reachable (%r), retrying in %ds", e, delay)
            time.sleep(delay)
            delay = min(delay * 2, 30)


def declare_topology(channel, exchange: str, retry_delay_ms: int) -> None:
    channel.exchange_declare(exchange, exchange_type="topic", durable=True)
    channel.queue_declare(DEAD_LETTER_QUEUE, durable=True)
    channel.queue_declare(NOTIFICATIONS_QUEUE, durable=True, arguments={
        "x-dead-letter-exchange": "", "x-dead-letter-routing-key": DEAD_LETTER_QUEUE,
    })
    channel.queue_declare(RETRY_QUEUE, durable=True, arguments={
        "x-message-ttl": retry_delay_ms,
        "x-dead-letter-exchange": "", "x-dead-letter-routing-key": NOTIFICATIONS_QUEUE,
    })
    for key in NOTIFICATION_KEYS:
        channel.queue_bind(NOTIFICATIONS_QUEUE, exchange, routing_key=key)
