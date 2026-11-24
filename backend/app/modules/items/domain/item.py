"""Found-item entity (FR1). Pure Python: no FastAPI or SQLAlchemy imports."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from app.modules.items.domain.states import STATES, ItemState, ItemStatus

MAX_PHOTOS = 3
MAX_PHOTO_BYTES = 5 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


@dataclass
class Photo:
    object_key: str
    content_type: str
    id: uuid.UUID = field(default_factory=uuid.uuid4)


@dataclass
class Item:
    title: str
    category: str
    location_found: str
    found_on: date
    private_details: str
    finder_id: str
    owner_student_id: str | None = None
    status: ItemStatus = ItemStatus.AVAILABLE
    returned_to: str | None = None
    returned_at: datetime | None = None
    photos: list[Photo] = field(default_factory=list)
    id: uuid.UUID = field(default_factory=uuid.uuid4)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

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

    def change_status(self, new_status: ItemStatus) -> None:
        self.status = new_status

    def record_handover(self, owner_id: str) -> None:
        self.returned_to = owner_id
        self.returned_at = datetime.now(timezone.utc)

    def can_manage(self, user_id: str, is_staff: bool) -> bool:
        return is_staff or user_id == self.finder_id
