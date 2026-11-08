"""Transition table of the State pattern: every (state, action) pair is checked."""
from datetime import date

import pytest

from app.modules.items.domain.item import Item
from app.modules.items.domain.states import ItemStatus as S
from app.shared.errors import InvalidTransition

ACTIONS = {
    "submit_claim": lambda i: i.submit_claim(),
    "approve_claim": lambda i: i.approve_claim("owner-1"),
    "reject_claim": lambda i: i.reject_claim(),
    "flag_unclaimed": lambda i: i.flag_unclaimed(),
}

# (start state, action) -> resulting state; any pair not listed must be rejected.
ALLOWED = {
    (S.AVAILABLE, "submit_claim"): S.CLAIM_PENDING,
    (S.AVAILABLE, "flag_unclaimed"): S.FLAGGED,
    (S.CLAIM_PENDING, "approve_claim"): S.RETURNED,
    (S.CLAIM_PENDING, "reject_claim"): S.AVAILABLE,
    (S.FLAGGED, "submit_claim"): S.CLAIM_PENDING,
}


def _item(status: S) -> Item:
    return Item(title="Phone", category="electronics", location_found="Block A",
                found_on=date(2026, 11, 1), private_details="Cracked corner", finder_id="f", status=status)


@pytest.mark.parametrize("start", list(S))
@pytest.mark.parametrize("action", list(ACTIONS))
def test_transition_table(start, action):
    item = _item(start)
    expected = ALLOWED.get((start, action))
    if expected is None:
        with pytest.raises(InvalidTransition):
            ACTIONS[action](item)
        assert item.status is start  # unchanged after a forbidden action
    else:
        ACTIONS[action](item)
        assert item.status is expected
