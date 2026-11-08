from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.modules.items.domain.item import Item
from app.modules.items.domain.states import STATES, ItemStatus
from app.modules.items.infrastructure.tables import ItemRow

_PUBLIC = [s.value for s, st in STATES.items() if st.publicly_listed]


def _to_domain(r: ItemRow) -> Item:
    return Item(
        id=r.id, title=r.title, category=r.category, location_found=r.location_found,
        found_on=r.found_on, private_details=r.private_details, finder_id=r.finder_id,
        status=ItemStatus(r.status), returned_to=r.returned_to, returned_at=r.returned_at,
        created_at=r.created_at,
    )


class SqlAlchemyItemRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def add(self, item: Item) -> Item:
        row = ItemRow(
            title=item.title, category=item.category, location_found=item.location_found,
            found_on=item.found_on, private_details=item.private_details, finder_id=item.finder_id,
            status=item.status.value, created_at=item.created_at,
        )
        self._s.add(row)
        self._s.flush()
        item.id = row.id
        return item

    def get(self, item_id: int) -> Item | None:
        row = self._s.get(ItemRow, item_id)
        return _to_domain(row) if row else None

    def save(self, item: Item) -> None:
        row = self._s.get(ItemRow, item.id)
        row.status = item.status.value
        row.returned_to = item.returned_to
        row.returned_at = item.returned_at
        self._s.flush()

    def list_public(self, query: str | None = None) -> list[Item]:
        stmt = select(ItemRow).where(ItemRow.status.in_(_PUBLIC)).order_by(ItemRow.id.desc())
        if query:
            like = f"%{query.lower()}%"
            # Prototype: LIKE search. Production: PostgreSQL full-text index (QA3).
            stmt = stmt.where(or_(ItemRow.title.ilike(like), ItemRow.category.ilike(like),
                                  ItemRow.location_found.ilike(like)))
        return [_to_domain(r) for r in self._s.scalars(stmt)]
