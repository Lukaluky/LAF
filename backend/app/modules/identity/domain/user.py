from dataclasses import dataclass, field
from datetime import datetime, timezone

from app.shared.auth import CurrentUser, Role


@dataclass
class User:
    student_id: str
    full_name: str
    password_hash: str
    role: Role = Role.STUDENT
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def as_current_user(self) -> CurrentUser:
        return CurrentUser(id=self.student_id, role=self.role)
