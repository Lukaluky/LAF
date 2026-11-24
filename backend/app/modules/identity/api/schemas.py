from pydantic import BaseModel, Field

from app.modules.identity.domain.user import User
from app.shared.auth import Role

STUDENT_ID = r"^\d{9}$"


class RegisterIn(BaseModel):
    student_id: str = Field(pattern=STUDENT_ID, examples=["220107143"])
    full_name: str = Field(min_length=2, max_length=120, examples=["Bulatkan Lukman"])
    password: str = Field(min_length=8, max_length=64)


class LoginIn(BaseModel):
    student_id: str = Field(min_length=1, max_length=64, examples=["220107143"])
    password: str = Field(min_length=1, max_length=64)


class UserOut(BaseModel):
    student_id: str
    full_name: str
    role: Role
    email: str

    @classmethod
    def build(cls, u: User, email_domain: str) -> "UserOut":
        return cls(student_id=u.student_id, full_name=u.full_name, role=u.role,
                   email=f"{u.student_id}@{email_domain}")


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
