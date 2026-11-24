"""Current user and the single authentication dependency (QA2).

The token is a JWT issued by the identity module after a student ID + password login.
Every route goes through get_current_user, so replacing it with University SSO later
changes only this file.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.shared.config import get_settings

_ALGORITHM = "HS256"
_bearer = HTTPBearer(auto_error=False)


class Role(str, Enum):
    STUDENT = "student"
    STAFF = "staff"
    ADMIN = "admin"


@dataclass(frozen=True)
class CurrentUser:
    id: str
    role: Role

    @property
    def is_staff(self) -> bool:
        return self.role in (Role.STAFF, Role.ADMIN)


def issue_token(user: CurrentUser) -> str:
    s = get_settings()
    exp = datetime.now(timezone.utc) + timedelta(minutes=s.jwt_ttl_minutes)
    return jwt.encode({"sub": user.id, "role": user.role.value, "exp": exp}, s.jwt_secret, _ALGORITHM)


def get_current_user(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> CurrentUser:
    if creds is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        claims = jwt.decode(creds.credentials, get_settings().jwt_secret, algorithms=[_ALGORITHM])
        return CurrentUser(id=claims["sub"], role=Role(claims["role"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid or expired token")
