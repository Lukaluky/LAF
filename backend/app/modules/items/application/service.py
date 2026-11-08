"""Public application service of the items module.

Other modules (claims) call ONLY these methods (ADR-001 dependency rule).
"""
from dataclasses import dataclass
from datetime import date

from app.modules.items.application.ports import ItemRepository
from app.modules.items.domain.item import Item
from app.shared.auth import CurrentUser
from app.shared.errors import BusinessRuleViolation, NotFound


@dataclass(frozen=True)
class ReportFoundItem:
    title: str
    category: str
    location_found: str
    found_on: date
    private_details: str


class ItemService:
    def __init__(self, repo: ItemRepository) -> None:
        self._repo = repo

    # --- use cases for the API ---
    def report_found(self, user: CurrentUser, cmd: ReportFoundItem) -> Item:
        if cmd.found_on > date.today():
            raise BusinessRuleViolation("found_on cannot be in the future")
        item = Item(
            title=cmd.title.strip(),
            category=cmd.category.strip().lower(),
            location_found=cmd.location_found.strip(),
            found_on=cmd.found_on,
            private_details=cmd.private_details.strip(),
            finder_id=user.id,
        )
        return self._repo.add(item)

    def get(self, item_id: int) -> Item:
        item = self._repo.get(item_id)
        if item is None:
            raise NotFound(f"Item {item_id} not found")
        return item

    def search(self, query: str | None = None) -> list[Item]:
        return self._repo.list_public(query)

    # --- called by the claims module ---
    def reserve_for_claim(self, item_id: int, claimant_id: str) -> Item:
        item = self.get(item_id)
        if item.finder_id == claimant_id:
            raise BusinessRuleViolation("The finder cannot claim the item they reported")
        item.submit_claim()  # state decides whether this is allowed
        self._repo.save(item)
        return item

    def complete_handover(self, item_id: int, owner_id: str) -> Item:
        item = self.get(item_id)
        item.approve_claim(owner_id)
        self._repo.save(item)
        return item

    def release_claim(self, item_id: int) -> Item:
        item = self.get(item_id)
        item.reject_claim()
        self._repo.save(item)
        return item

    # --- called by the background worker (FR6, not scheduled in the prototype) ---
    def flag_unclaimed(self, item_id: int) -> Item:
        item = self.get(item_id)
        item.flag_unclaimed()
        self._repo.save(item)
        return item
