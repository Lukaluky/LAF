"""In-memory repository for unit tests (no database)."""
import copy
import itertools

from app.modules.items.domain.item import Item


class InMemoryItemRepository:
    def __init__(self) -> None:
        self._rows: dict[int, Item] = {}
        self._ids = itertools.count(1)

    def add(self, item: Item) -> Item:
        item.id = next(self._ids)
        self._rows[item.id] = copy.deepcopy(item)
        return item

    def get(self, item_id: int) -> Item | None:
        item = self._rows.get(item_id)
        return copy.deepcopy(item) if item else None

    def save(self, item: Item) -> None:
        self._rows[item.id] = copy.deepcopy(item)

    def list_public(self, query: str | None = None) -> list[Item]:
        items = [i for i in self._rows.values() if i.state.publicly_listed]
        if query:
            q = query.lower()
            items = [i for i in items if q in f"{i.title} {i.category} {i.location_found}".lower()]
        return [copy.deepcopy(i) for i in sorted(items, key=lambda i: -i.id)]
