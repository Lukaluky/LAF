from dataclasses import dataclass


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str


class TemporaryDeliveryError(Exception):
    """Mail server unavailable or busy: worth retrying later."""


class PermanentDeliveryError(Exception):
    """Recipient rejected or message invalid: retrying will not help."""
