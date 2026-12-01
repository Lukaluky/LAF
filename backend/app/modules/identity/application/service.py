"""Login with student ID + password; issues the JWT used by shared/auth.py (ADR-006)."""
import logging

from app.modules.identity.application.ports import LoginThrottle, PasswordHasher, UserRepository
from app.modules.identity.domain.user import User
from app.shared.auth import Role, issue_token
from app.shared.errors import BusinessRuleViolation, InvalidCredentials, NotFound, TooManyAttempts
from app.shared.observability import AUTH_FAILURES, log_event

log = logging.getLogger("laf.identity")


class IdentityService:
    def __init__(self, users: UserRepository, hasher: PasswordHasher, throttle: LoginThrottle) -> None:
        self._users = users
        self._hasher = hasher
        self._throttle = throttle
        self._dummy_hash: str | None = None

    def register(self, student_id: str, full_name: str, password: str) -> tuple[User, str]:
        if self._users.get(student_id):
            raise BusinessRuleViolation("This student ID is already registered")
        user = User(student_id=student_id, full_name=full_name.strip(),
                    password_hash=self._hasher.hash(password))
        self._users.add(user)
        log_event(log, logging.INFO, "user registered", student_id=student_id)
        return user, issue_token(user.as_current_user())

    def login(self, student_id: str, password: str, client: str = "-") -> tuple[User, str]:
        key = f"{student_id}|{client}"
        if self._throttle.is_blocked(key):
            AUTH_FAILURES.labels("throttled").inc()
            log_event(log, logging.WARNING, "login throttled", student_id=student_id, client=client)
            raise TooManyAttempts("Too many failed attempts, try again in a few minutes")
        user = self._users.get(student_id)
        if user is None:
            self._hasher.verify(password, self._dummy())
        if user is None or not self._hasher.verify(password, user.password_hash):
            self._throttle.failure(key)
            reason = "unknown_user" if user is None else "wrong_password"
            AUTH_FAILURES.labels(reason).inc()
            log_event(log, logging.WARNING, "login failed", student_id=student_id, client=client, reason=reason)
            raise InvalidCredentials("Wrong student ID or password")
        self._throttle.reset(key)
        return user, issue_token(user.as_current_user())

    def profile(self, student_id: str) -> User:
        user = self._users.get(student_id)
        if user is None:
            raise NotFound("User not found")
        return user

    def ensure_staff(self, staff_id: str, full_name: str, password: str) -> None:
        if not self._users.get(staff_id):
            self._users.add(User(student_id=staff_id, full_name=full_name,
                                 password_hash=self._hasher.hash(password), role=Role.STAFF))

    def _dummy(self) -> str:
        # Unknown IDs still pay the bcrypt cost, so response time does not reveal registered IDs.
        if self._dummy_hash is None:
            self._dummy_hash = self._hasher.hash("dummy-password")
        return self._dummy_hash
