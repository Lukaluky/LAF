import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.modules.claims.domain.claim import Claim, ClaimStatus
from app.modules.items.domain.item import Item


class SubmitClaimIn(BaseModel):
    proof: str = Field(min_length=10, max_length=1000,
                       examples=["Blue notebook inside, my initials A. K. on the first page"])


class RejectClaimIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500, examples=["Description does not match"])


class ClaimOut(BaseModel):
    id: uuid.UUID
    item_id: uuid.UUID
    item_title: str
    claimant_id: str
    status: ClaimStatus
    created_at: datetime
    decided_by: str | None
    decided_at: datetime | None
    reject_reason: str | None

    @classmethod
    def build(cls, c: Claim, item: Item) -> "ClaimOut":
        return cls(id=c.id, item_id=c.item_id, item_title=item.title, claimant_id=c.claimant_id,
                   status=c.status, created_at=c.created_at, decided_by=c.decided_by,
                   decided_at=c.decided_at, reject_reason=c.reject_reason)


class ClaimStaffOut(ClaimOut):
    """Staff compare the claimant's proof with the finder's private details."""

    proof: str
    item_private_details: str
    item_location_found: str

    @classmethod
    def build(cls, c: Claim, item: Item) -> "ClaimStaffOut":
        return cls(**ClaimOut.build(c, item).model_dump(), proof=c.proof,
                   item_private_details=item.private_details,
                   item_location_found=item.location_found)
