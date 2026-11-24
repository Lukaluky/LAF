import uuid

from fastapi import APIRouter, Depends

from app.dependencies import get_claim_service, get_item_service
from app.modules.claims.api.schemas import ClaimOut, ClaimStaffOut, RejectClaimIn, SubmitClaimIn
from app.modules.claims.application.service import ClaimService
from app.modules.claims.domain.claim import ClaimStatus
from app.modules.items.application.service import ItemService
from app.shared.auth import CurrentUser, get_current_user

router = APIRouter(tags=["claims"])


@router.post("/items/{item_id}/claims", status_code=201, response_model=ClaimOut,
             summary="Owner claims a found item (FR5)")
def submit_claim(item_id: uuid.UUID, body: SubmitClaimIn, user: CurrentUser = Depends(get_current_user),
                 claims: ClaimService = Depends(get_claim_service),
                 items: ItemService = Depends(get_item_service)):
    claim = claims.submit(user, item_id, body.proof)
    return ClaimOut.build(claim, items.get(claim.item_id))


@router.get("/claims/mine", response_model=list[ClaimOut], summary="My claims")
def my_claims(user: CurrentUser = Depends(get_current_user),
              claims: ClaimService = Depends(get_claim_service),
              items: ItemService = Depends(get_item_service)):
    return [ClaimOut.build(c, items.get(c.item_id)) for c in claims.mine(user)]


@router.get("/claims", response_model=list[ClaimStaffOut], summary="Staff claim queue")
def list_claims(status: ClaimStatus | None = None, user: CurrentUser = Depends(get_current_user),
                claims: ClaimService = Depends(get_claim_service),
                items: ItemService = Depends(get_item_service)):
    return [ClaimStaffOut.build(c, items.get(c.item_id)) for c in claims.list(user, status)]


@router.post("/claims/{claim_id}/approve", response_model=ClaimStaffOut,
             summary="Staff verifies the owner and records the handover")
def approve_claim(claim_id: uuid.UUID, user: CurrentUser = Depends(get_current_user),
                  claims: ClaimService = Depends(get_claim_service),
                  items: ItemService = Depends(get_item_service)):
    claim = claims.approve(user, claim_id)
    return ClaimStaffOut.build(claim, items.get(claim.item_id))


@router.post("/claims/{claim_id}/reject", response_model=ClaimStaffOut)
def reject_claim(claim_id: uuid.UUID, body: RejectClaimIn, user: CurrentUser = Depends(get_current_user),
                 claims: ClaimService = Depends(get_claim_service),
                 items: ItemService = Depends(get_item_service)):
    claim = claims.reject(user, claim_id, body.reason)
    return ClaimStaffOut.build(claim, items.get(claim.item_id))
