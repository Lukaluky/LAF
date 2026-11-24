"""Simple in-process event bus (Week 13: publish/subscribe without a broker).

Publishers do not know their consumers: they call publish(event) and the bus
calls every handler subscribed to that event type, synchronously, inside the
same request/transaction. No Kafka or RabbitMQ is needed for the prototype.
"""
from collections import defaultdict
from collections.abc import Callable
from typing import Any

Handler = Callable[[Any], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[Handler]] = defaultdict(list)
        self.published: list[Any] = []  # every published event, useful for tests and debugging

    def subscribe(self, event_type: type, handler: Handler) -> None:
        self._handlers[event_type].append(handler)

    def publish(self, event: Any) -> None:
        self.published.append(event)
        for handler in self._handlers[type(event)]:
            handler(event)
