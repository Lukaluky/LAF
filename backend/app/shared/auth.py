"""Current-user model and the single authentication dependency.

Prototype note: the real system validates a University SSO token (OIDC).
In Milestone 3 the SSO adapter is stubbed: the user id and role come from
the X-User-Id / X-User-Role headers. Every route still goes through this one
dependency, so swapping in the SSO adapter later changes only this file.
"""
from dataclasses import dataclass
from enum import Enum

from fastapi import Header, HTTPException


class Role(str, Enum):
    OWNER = "owner"      # student/staff member who reports, searches and claims
    STAFF = "staff"      # lost-and-found desk staff
    ADMIN = "admin"


@dataclass(frozen=True)
class CurrentUser:
    id: str
    role: Role

    @property
    def is_staff(self) -> bool:
        return self.role in (Role.STAFF, Role.ADMIN)


def get_current_user(
    x_user_id: str | None = Header(default=None, description="Prototype stand-in for the SSO subject"),
    x_user_role: Role = Header(default=Role.OWNER, description="owner | staff | admin"),
) -> CurrentUser:
    if not x_user_id:
        raise HTTPException(status_code=401, detail="Missing X-User-Id header (SSO stub)")
    return CurrentUser(id=x_user_id, role=x_user_role)
