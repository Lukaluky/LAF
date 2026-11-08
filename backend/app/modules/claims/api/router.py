from fastapi import APIRouter, Depends

from app.dependencies import get_claim_service
from app.modules.claims.api.schemas import ClaimOut, ClaimStaffOut, RejectClaimIn, SubmitClaimIn
from app.modules.claims.application.service import ClaimService
from app.modules.claims.domain.claim import ClaimStatus
from app.shared.auth import CurrentUser, get_current_user

router = APIRouter(tags=["claims"])


@router.post("/items/{item_id}/claims", status_code=201, response_model=ClaimOut,
             summary="Owner claims a found item (FR5)")
def submit_claim(item_id: int, body: SubmitClaimIn, user: CurrentUser = Depends(get_current_user),
                 claims: ClaimService = Depends(get_claim_service)):
    return ClaimOut.from_domain(claims.submit(user, item_id, body.proof))


@router.get("/claims", response_model=list[ClaimStaffOut], summary="Staff claim queue")
def list_claims(status: ClaimStatus | None = None, user: CurrentUser = Depends(get_current_user),
                claims: ClaimService = Depends(get_claim_service)):
    return [ClaimStaffOut.from_domain(c) for c in claims.list(user, status)]


@router.post("/claims/{claim_id}/approve", response_model=ClaimStaffOut,
             summary="Staff verifies the owner and records the handover")
def approve_claim(claim_id: int, user: CurrentUser = Depends(get_current_user),
                  claims: ClaimService = Depends(get_claim_service)):
    return ClaimStaffOut.from_domain(claims.approve(user, claim_id))


@router.post("/claims/{claim_id}/reject", response_model=ClaimStaffOut)
def reject_claim(claim_id: int, body: RejectClaimIn, user: CurrentUser = Depends(get_current_user),
                 claims: ClaimService = Depends(get_claim_service)):
    return ClaimStaffOut.from_domain(claims.reject(user, claim_id, body.reason))
