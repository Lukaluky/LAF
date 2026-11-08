from typing import Protocol


class Notifier(Protocol):
    """Port for notifications. The API only queues them; the worker sends email later."""

    def send(self, recipient_id: str, subject: str, body: str) -> None: ...
