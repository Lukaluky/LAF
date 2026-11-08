"""Unit tests of the 'report and claim a found item' flow (in-memory repositories)."""
import pytest

from app.modules.claims.domain.claim import ClaimStatus
from app.modules.items.domain.states import ItemStatus
from app.shared.errors import BusinessRuleViolation, InvalidTransition, PermissionDenied
from tests.conftest import FINDER, OTHER, OWNER, STAFF


# 1. Normal successful case
def test_owner_claims_item_and_staff_approves_handover(world):
    item = world.report_backpack()
    assert item.status is ItemStatus.AVAILABLE

    claim = world.claims.submit(OWNER, item.id, "Blue notebook inside with my initials A.K.")
    assert claim.status is ClaimStatus.PENDING
    assert world.items.get(item.id).status is ItemStatus.CLAIM_PENDING

    approved = world.claims.approve(STAFF, claim.id)

    stored = world.items.get(item.id)
    assert approved.status is ClaimStatus.APPROVED and approved.decided_by == STAFF.id
    assert stored.status is ItemStatus.RETURNED
    assert stored.returned_to == OWNER.id and stored.returned_at is not None
    assert [m.recipient_id for m in world.notifier.sent] == ["staff-desk", OWNER.id]
    assert stored not in world.items.search()  # returned items leave public search


# 2. Invalid / failure case
def test_non_staff_cannot_approve_and_attempt_is_audited(world):
    item = world.report_backpack()
    claim = world.claims.submit(OWNER, item.id, "Blue notebook inside with my initials A.K.")

    with pytest.raises(PermissionDenied):
        world.claims.approve(OWNER, claim.id)  # owner tries to approve own claim

    assert world.items.get(item.id).status is ItemStatus.CLAIM_PENDING  # nothing released
    denied = [e for e in world.audit_repo.entries if e.outcome == "denied"]
    assert len(denied) == 1
    assert (denied[0].actor_id, denied[0].action, denied[0].target) == (OWNER.id, "approve_claim", f"claim:{claim.id}")


def test_finder_cannot_claim_the_item_they_reported(world):
    item = world.report_backpack()
    with pytest.raises(BusinessRuleViolation):
        world.claims.submit(FINDER, item.id, "This is my backpack, trust me")
    assert world.items.get(item.id).status is ItemStatus.AVAILABLE


# 3. Business rule / design case (State pattern)
def test_only_one_open_claim_and_returned_item_is_final(world):
    item = world.report_backpack()
    first = world.claims.submit(OWNER, item.id, "Blue notebook inside with my initials A.K.")

    with pytest.raises(InvalidTransition):  # CLAIM_PENDING does not accept a second claim
        world.claims.submit(OTHER, item.id, "I think this black backpack is mine")

    world.claims.approve(STAFF, first.id)
    with pytest.raises(InvalidTransition):  # RETURNED is final
        world.claims.submit(OTHER, item.id, "I think this black backpack is mine")


def test_rejected_claim_makes_item_claimable_again(world):
    item = world.report_backpack()
    wrong = world.claims.submit(OTHER, item.id, "Red wallet inside, I am sure")
    world.claims.reject(STAFF, wrong.id, "Description does not match the private details")

    assert world.items.get(item.id).status is ItemStatus.AVAILABLE
    right = world.claims.submit(OWNER, item.id, "Blue notebook inside with my initials A.K.")
    world.claims.approve(STAFF, right.id)
    assert world.items.get(item.id).returned_to == OWNER.id
