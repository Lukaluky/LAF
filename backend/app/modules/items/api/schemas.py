import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.modules.items.domain.item import Item
from app.modules.items.domain.states import ItemStatus

STUDENT_ID = r"^\d{9}$"


class ReportFoundItemIn(BaseModel):
    title: str = Field(min_length=2, max_length=120, examples=["Black backpack"])
    category: str = Field(min_length=2, max_length=40, examples=["bags"])
    location_found: str = Field(min_length=2, max_length=120, examples=["Library, 2nd floor"])
    found_on: date
    private_details: str = Field(min_length=3, max_length=500,
                                 examples=["Contains a blue notebook with name 'A. K.' inside"])
    owner_student_id: str | None = Field(default=None, pattern=STUDENT_ID, examples=["220107143"],
                                         description="Set when the owner is known, e.g. from a student card")


class ItemPublicOut(BaseModel):
    """What any logged-in user sees: no private details, no finder or owner id (QA2)."""

    id: uuid.UUID
    title: str
    category: str
    location_found: str
    found_on: date
    status: ItemStatus
    created_at: datetime
    photo_urls: list[str]
    for_you: bool
    is_mine: bool

    @classmethod
    def build(cls, i: Item, urls: list[str], user_id: str) -> "ItemPublicOut":
        return cls(id=i.id, title=i.title, category=i.category, location_found=i.location_found,
                   found_on=i.found_on, status=i.status, created_at=i.created_at, photo_urls=urls,
                   for_you=i.owner_student_id == user_id, is_mine=i.finder_id == user_id)


class ItemStaffOut(ItemPublicOut):
    """Staff and the finder also see the private fields."""

    private_details: str
    finder_id: str
    owner_student_id: str | None
    returned_to: str | None
    returned_at: datetime | None

    @classmethod
    def build(cls, i: Item, urls: list[str], user_id: str) -> "ItemStaffOut":
        return cls(**ItemPublicOut.build(i, urls, user_id).model_dump(),
                   private_details=i.private_details, finder_id=i.finder_id,
                   owner_student_id=i.owner_student_id, returned_to=i.returned_to,
                   returned_at=i.returned_at)


class PhotoOut(BaseModel):
    id: uuid.UUID
    url: str
