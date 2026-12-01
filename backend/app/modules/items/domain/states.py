"""State pattern for the found-item lifecycle (see docs/adr/0002-state-pattern-item-lifecycle.md).

    AVAILABLE ──submit_claim──▶ CLAIM_PENDING ──approve_claim──▶ RETURNED (final)
        │  ▲                        │
        │  └──────reject_claim──────┘
        └──flag_unclaimed (90 days, FR6)──▶ FLAGGED ──submit_claim──▶ CLAIM_PENDING

Each state class allows only its own transitions; every other action raises
InvalidTransition. The Item entity delegates to its current state object.
"""
from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from app.shared.errors import InvalidTransition

if TYPE_CHECKING:
    from app.modules.items.domain.item import Item


class ItemStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    CLAIM_PENDING = "CLAIM_PENDING"
    RETURNED = "RETURNED"
    FLAGGED = "FLAGGED"


class ItemState:
    """Base state: every action is forbidden unless a subclass allows it."""

    status: ItemStatus
    publicly_listed: bool = True  # shown in public search
    claimable: bool = False  # a new claim may be submitted

    def submit_claim(self, item: Item) -> None:
        self._deny("submit a claim for")

    def approve_claim(self, item: Item, owner_id: str) -> None:
        self._deny("approve a claim for")

    def reject_claim(self, item: Item) -> None:
        self._deny("reject a claim for")

    def flag_unclaimed(self, item: Item) -> None:
        self._deny("flag")

    def _deny(self, action: str) -> None:
        raise InvalidTransition(f"Cannot {action} an item in status {self.status.value}")


class AvailableState(ItemState):
    status = ItemStatus.AVAILABLE
    claimable = True

    def submit_claim(self, item: Item) -> None:
        item.change_status(ItemStatus.CLAIM_PENDING)

    def flag_unclaimed(self, item: Item) -> None:
        item.change_status(ItemStatus.FLAGGED)


class ClaimPendingState(ItemState):
    status = ItemStatus.CLAIM_PENDING

    def approve_claim(self, item: Item, owner_id: str) -> None:
        item.record_handover(owner_id)
        item.change_status(ItemStatus.RETURNED)

    def reject_claim(self, item: Item) -> None:
        item.change_status(ItemStatus.AVAILABLE)


class FlaggedState(ItemState):
    """Unclaimed for 90 days (FR6). The owner can still claim it before disposal."""

    status = ItemStatus.FLAGGED
    claimable = True

    def submit_claim(self, item: Item) -> None:
        item.change_status(ItemStatus.CLAIM_PENDING)


class ReturnedState(ItemState):
    """Final state: the item was handed over; nothing else may change."""

    status = ItemStatus.RETURNED
    publicly_listed = False


# States hold no data, so one shared instance per status is enough.
STATES: dict[ItemStatus, ItemState] = {
    s.status: s for s in (AvailableState(), ClaimPendingState(), FlaggedState(), ReturnedState())
}
