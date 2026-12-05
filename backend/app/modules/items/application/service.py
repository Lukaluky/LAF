"""Public application service of the items module (ADR-001: other modules call only this)."""
import uuid
from dataclasses import dataclass
from datetime import date

from app.modules.audit.application.service import AuditService
from app.modules.items.application.ports import ItemRepository, PhotoStorage
from app.modules.items.domain.item import (MAX_PHOTO_BYTES, MAX_PHOTOS, PHOTO_TYPES, Item,
                                           Photo, detect_photo_type)
from app.shared.auth import CurrentUser
from app.shared.errors import BusinessRuleViolation, NotFound, PermissionDenied
from app.shared.events import ITEM_OWNER_IDENTIFIED, ITEM_REPORTED, EventPublisher


@dataclass(frozen=True)
class ReportFoundItem:
    title: str
    category: str
    location_found: str
    found_on: date
    private_details: str
    owner_student_id: str | None = None


class ItemService:
    def __init__(self, repo: ItemRepository, events: EventPublisher, audit: AuditService,
                 storage: PhotoStorage) -> None:
        self._repo = repo
        self._events = events
        self._audit = audit
        self._storage = storage

    def report_found(self, user: CurrentUser, cmd: ReportFoundItem) -> Item:
        if cmd.found_on > date.today():
            raise BusinessRuleViolation("found_on cannot be in the future")
        owner = (cmd.owner_student_id or "").strip() or None
        if owner == user.id:
            raise BusinessRuleViolation("You cannot report an item as found for yourself")
        item = self._repo.add(Item(
            title=cmd.title.strip(),
            category=cmd.category.strip().lower(),
            location_found=cmd.location_found.strip(),
            found_on=cmd.found_on,
            private_details=cmd.private_details.strip(),
            finder_id=user.id,
            owner_student_id=owner,
        ))
        self._events.publish(ITEM_REPORTED, {
            "item_id": str(item.id), "title": item.title, "finder_id": user.id,
            "finder_is_staff": user.is_staff,
        })
        if owner:
            self._events.publish(ITEM_OWNER_IDENTIFIED, {
                "item_id": str(item.id), "title": item.title,
                "location_found": item.location_found, "found_on": item.found_on.isoformat(),
                "owner_student_id": owner,
            })
        return item

    def add_photo(self, user: CurrentUser, item_id: uuid.UUID, data: bytes, content_type: str) -> Photo:
        item = self.get(item_id)
        if not item.can_manage(user.id, user.is_staff):
            self._audit.record(user.id, "add_photo", f"item:{item_id}", "denied")
            raise PermissionDenied("Only the finder or staff can add photos")
        if content_type not in PHOTO_TYPES or detect_photo_type(data) != content_type:
            raise BusinessRuleViolation("Only real JPEG, PNG or WebP photos are allowed")
        if len(data) > MAX_PHOTO_BYTES:
            raise BusinessRuleViolation("A photo must be at most 5 MB")
        if len(item.photos) >= MAX_PHOTOS:
            raise BusinessRuleViolation(f"An item can have at most {MAX_PHOTOS} photos")
        photo = Photo(object_key="", content_type=content_type)
        photo.object_key = f"items/{item.id}/{photo.id}.{PHOTO_TYPES[content_type]}"
        self._storage.put(photo.object_key, data, content_type)
        self._repo.add_photo(item.id, photo)
        return photo

    def photo_url(self, photo: Photo) -> str:
        return self._storage.url(photo.object_key)

    def photo_urls(self, item: Item) -> list[str]:
        return [self.photo_url(p) for p in item.photos]

    def get(self, item_id: uuid.UUID, for_update: bool = False) -> Item:
        item = self._repo.get(item_id, for_update=for_update)
        if item is None:
            raise NotFound(f"Item {item_id} not found")
        return item

    def search(self, query: str | None = None, limit: int | None = None, offset: int = 0) -> list[Item]:
        return self._repo.list_public(query, limit=limit, offset=offset)

    def found_for(self, user: CurrentUser) -> list[Item]:
        return self._repo.list_public(owner_student_id=user.id)

    def reported_by(self, user: CurrentUser) -> list[Item]:
        return self._repo.list_by_finder(user.id)

    def list_all(self) -> list[Item]:
        return self._repo.list_all()

    def reserve_for_claim(self, item_id: uuid.UUID, claimant_id: str) -> Item:
        item = self.get(item_id, for_update=True)
        if item.finder_id == claimant_id:
            raise BusinessRuleViolation("The finder cannot claim the item they reported")
        item.submit_claim()
        self._repo.save(item)
        return item

    def complete_handover(self, item_id: uuid.UUID, owner_id: str) -> Item:
        item = self.get(item_id, for_update=True)
        item.approve_claim(owner_id)
        self._repo.save(item)
        return item

    def release_claim(self, item_id: uuid.UUID) -> Item:
        item = self.get(item_id, for_update=True)
        item.reject_claim()
        self._repo.save(item)
        return item

    def flag_unclaimed(self, item_id: uuid.UUID) -> Item:
        item = self.get(item_id, for_update=True)
        item.flag_unclaimed()
        self._repo.save(item)
        return item
