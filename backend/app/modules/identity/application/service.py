"""Login with student ID + password; issues the JWT used by shared/auth.py."""
from app.modules.identity.application.ports import PasswordHasher, UserRepository
from app.modules.identity.domain.user import User
from app.shared.auth import Role, issue_token
from app.shared.errors import BusinessRuleViolation, InvalidCredentials, NotFound


class IdentityService:
    def __init__(self, users: UserRepository, hasher: PasswordHasher) -> None:
        self._users = users
        self._hasher = hasher

    def register(self, student_id: str, full_name: str, password: str) -> tuple[User, str]:
        if self._users.get(student_id):
            raise BusinessRuleViolation("This student ID is already registered")
        user = User(student_id=student_id, full_name=full_name.strip(),
                    password_hash=self._hasher.hash(password))
        self._users.add(user)
        return user, issue_token(user.as_current_user())

    def login(self, student_id: str, password: str) -> tuple[User, str]:
        user = self._users.get(student_id)
        if user is None or not self._hasher.verify(password, user.password_hash):
            raise InvalidCredentials("Wrong student ID or password")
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
