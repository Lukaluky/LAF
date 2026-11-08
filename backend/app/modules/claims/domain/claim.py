"""Ownership claim entity (FR5)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

from app.shared.errors import InvalidTransition


class ClaimStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


@dataclass
class Claim:
    item_id: int
    claimant_id: str
    proof: str  # owner's description of private details, checked by staff at the desk
    status: ClaimStatus = ClaimStatus.PENDING
    decided_by: str | None = None
    decided_at: datetime | None = None
    reject_reason: str | None = None
    id: int | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def approve(self, staff_id: str) -> None:
        self._decide(staff_id)
        self.status = ClaimStatus.APPROVED

    def reject(self, staff_id: str, reason: str) -> None:
        self._decide(staff_id)
        self.status = ClaimStatus.REJECTED
        self.reject_reason = reason

    def _decide(self, staff_id: str) -> None:
        # A claim has only one decision, so a simple guard is enough here (no State pattern).
        if self.status is not ClaimStatus.PENDING:
            raise InvalidTransition(f"Claim {self.id} is already {self.status.value}")
        self.decided_by = staff_id
        self.decided_at = datetime.now(timezone.utc)
