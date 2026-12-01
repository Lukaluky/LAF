"""In-memory repository for unit tests (no database)."""
import copy
import uuid

from app.modules.items.domain.item import Item, Photo


class InMemoryItemRepository:
    def __init__(self) -> None:
        self._rows: dict[uuid.UUID, Item] = {}

    def add(self, item: Item) -> Item:
        self._rows[item.id] = copy.deepcopy(item)
        return item

    def get(self, item_id: uuid.UUID, for_update: bool = False) -> Item | None:
        item = self._rows.get(item_id)
        return copy.deepcopy(item) if item else None

    def save(self, item: Item) -> None:
        self._rows[item.id].status = item.status
        self._rows[item.id].returned_to = item.returned_to
        self._rows[item.id].returned_at = item.returned_at

    def add_photo(self, item_id: uuid.UUID, photo: Photo) -> None:
        self._rows[item_id].photos.append(copy.deepcopy(photo))

    def list_public(self, query: str | None = None, owner_student_id: str | None = None,
                    limit: int | None = None, offset: int = 0) -> list[Item]:
        items = [i for i in self._rows.values() if i.state.publicly_listed]
        if query:
            q = query.lower()
            items = [i for i in items if q in f"{i.title} {i.category} {i.location_found}".lower()]
        if owner_student_id:
            items = [i for i in items if i.owner_student_id == owner_student_id]
        ordered = sorted(items, key=lambda i: i.created_at, reverse=True)
        end = None if limit is None else offset + limit
        return [copy.deepcopy(i) for i in ordered[offset:end]]

    def list_by_finder(self, finder_id: str) -> list[Item]:
        return [copy.deepcopy(i) for i in self._rows.values() if i.finder_id == finder_id]

    def list_all(self) -> list[Item]:
        return [copy.deepcopy(i) for i in sorted(self._rows.values(), key=lambda i: i.created_at, reverse=True)]
