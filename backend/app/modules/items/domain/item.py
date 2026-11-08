"""Found-item entity (FR1). Pure Python: no FastAPI or SQLAlchemy imports."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from app.modules.items.domain.states import STATES, ItemState, ItemStatus


@dataclass
class Item:
    title: str
    category: str
    location_found: str
    found_on: date
    private_details: str  # e.g. serial number, contents; shown only to staff (QA2)
    finder_id: str
    status: ItemStatus = ItemStatus.AVAILABLE
    returned_to: str | None = None
    returned_at: datetime | None = None
    id: int | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # --- State pattern context: delegate to the current state object ---
    @property
    def state(self) -> ItemState:
        return STATES[self.status]

    def submit_claim(self) -> None:
        self.state.submit_claim(self)

    def approve_claim(self, owner_id: str) -> None:
        self.state.approve_claim(self, owner_id)

    def reject_claim(self) -> None:
        self.state.reject_claim(self)

    def flag_unclaimed(self) -> None:
        self.state.flag_unclaimed(self)

    # --- called only by state objects ---
    def change_status(self, new_status: ItemStatus) -> None:
        self.status = new_status

    def record_handover(self, owner_id: str) -> None:
        self.returned_to = owner_id
        self.returned_at = datetime.now(timezone.utc)
