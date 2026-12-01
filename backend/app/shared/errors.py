"""Error types shared by all modules. The API layer maps them to HTTP codes."""


class DomainError(Exception):
    """Base class for expected business errors."""


class NotFound(DomainError):
    """Requested entity does not exist (HTTP 404)."""


class InvalidTransition(DomainError):
    """Action is not allowed in the entity's current state (HTTP 409)."""


class BusinessRuleViolation(DomainError):
    """A business rule forbids the action (HTTP 409)."""


class PermissionDenied(DomainError):
    """The user's role does not allow the action (HTTP 403).

    Raised only after the denied attempt was written to the audit log,
    so the request transaction must still be committed (see shared/db.py).
    """


class InvalidCredentials(DomainError):
    """Login failed (HTTP 401)."""


class TooManyAttempts(DomainError):
    """Too many failed logins from this client for this account (HTTP 429)."""
