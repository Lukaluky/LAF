from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.claims.domain.claim import Claim, ClaimStatus


class SubmitClaimIn(BaseModel):
    proof: str = Field(min_length=10, max_length=1000,
                       examples=["Blue notebook inside, my initials A. K. on the first page"])


class RejectClaimIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500, examples=["Description does not match"])


class ClaimOut(BaseModel):
    id: int
    item_id: int
    claimant_id: str
    status: ClaimStatus
    decided_by: str | None
    decided_at: datetime | None
    reject_reason: str | None

    @classmethod
    def from_domain(cls, c: Claim) -> "ClaimOut":
        return cls(id=c.id, item_id=c.item_id, claimant_id=c.claimant_id, status=c.status,
                   decided_by=c.decided_by, decided_at=c.decided_at, reject_reason=c.reject_reason)


class ClaimStaffOut(ClaimOut):
    proof: str

    @classmethod
    def from_domain(cls, c: Claim) -> "ClaimStaffOut":
        return cls(**ClaimOut.from_domain(c).model_dump(), proof=c.proof)
