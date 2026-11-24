import bcrypt
from sqlalchemy.orm import Session

from app.modules.identity.domain.user import User
from app.modules.identity.infrastructure.tables import UserRow
from app.shared.auth import Role


class SqlAlchemyUserRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def get(self, student_id: str) -> User | None:
        r = self._s.get(UserRow, student_id)
        if r is None:
            return None
        return User(student_id=r.student_id, full_name=r.full_name, password_hash=r.password_hash,
                    role=Role(r.role), created_at=r.created_at)

    def add(self, user: User) -> None:
        self._s.add(UserRow(student_id=user.student_id, full_name=user.full_name,
                            password_hash=user.password_hash, role=user.role.value,
                            created_at=user.created_at))
        self._s.flush()


class BcryptHasher:
    def hash(self, password: str) -> str:
        return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    def verify(self, password: str, hashed: str) -> bool:
        return bcrypt.checkpw(password.encode(), hashed.encode())
