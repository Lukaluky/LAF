"""Unit tests of the 'report and claim a found item' flow (in-memory repositories)."""
import pytest

from app.modules.claims.domain.claim import ClaimStatus
from app.modules.items.domain.states import ItemStatus
from app.shared.errors import BusinessRuleViolation, InvalidTransition, PermissionDenied
from app.shared.events import ITEM_OWNER_IDENTIFIED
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
    assert world.events.types == ["item.reported", "claim.submitted", "claim.approved"]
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


# 4. Owner identified by student ID -> event for RabbitMQ
def test_item_with_owner_student_id_publishes_event(world):
    item = world.report_backpack(owner_student_id=OWNER.id)
    [reported, event] = world.events.events
    assert reported.type == "item.reported"
    assert event.type == ITEM_OWNER_IDENTIFIED
    assert event.payload["owner_student_id"] == OWNER.id and event.payload["item_id"] == str(item.id)
    assert [i.id for i in world.items.found_for(OWNER)] == [item.id]
    assert world.items.found_for(OTHER) == []


def test_item_without_owner_publishes_only_the_confirmation(world):
    world.report_backpack()
    assert world.events.types == ["item.reported"]


def test_finder_cannot_name_themselves_as_owner(world):
    with pytest.raises(BusinessRuleViolation):
        world.report_backpack(owner_student_id=FINDER.id)


# 5. Photos: only finder/staff, at most 3, only images
def test_photo_rules(world):
    jpeg = b"\xff\xd8\xff\xe0" + b"0" * 64
    item = world.report_backpack()
    for _ in range(3):
        world.items.add_photo(FINDER, item.id, jpeg, "image/jpeg")
    with pytest.raises(BusinessRuleViolation):
        world.items.add_photo(FINDER, item.id, jpeg, "image/jpeg")
    with pytest.raises(PermissionDenied):
        world.items.add_photo(OWNER, item.id, jpeg, "image/jpeg")
    with pytest.raises(BusinessRuleViolation):
        world.items.add_photo(STAFF, item.id, jpeg + b"x" * (5 * 1024 * 1024), "image/jpeg")
    assert len(world.items.get(item.id).photos) == 3
    assert [e.action for e in world.audit_repo.entries] == ["add_photo"]


def test_file_renamed_to_jpeg_is_rejected(world):
    item = world.report_backpack()
    with pytest.raises(BusinessRuleViolation):
        world.items.add_photo(FINDER, item.id, b"MZ\x90\x00 not an image", "image/jpeg")
    assert world.items.get(item.id).photos == []
