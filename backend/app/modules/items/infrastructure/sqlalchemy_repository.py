import uuid
from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.modules.items.domain.item import Item, Photo
from app.modules.items.domain.states import STATES, ItemStatus
from app.modules.items.infrastructure.tables import ItemPhotoRow, ItemRow

_PUBLIC = [s.value for s, st in STATES.items() if st.publicly_listed]


def _to_domain(r: ItemRow) -> Item:
    return Item(
        id=r.id, title=r.title, category=r.category, location_found=r.location_found,
        found_on=r.found_on, private_details=r.private_details, finder_id=r.finder_id,
        owner_student_id=r.owner_student_id, status=ItemStatus(r.status),
        returned_to=r.returned_to, returned_at=r.returned_at, created_at=r.created_at,
        photos=[Photo(id=p.id, object_key=p.object_key, content_type=p.content_type) for p in r.photos],
    )


class SqlAlchemyItemRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def add(self, item: Item) -> Item:
        self._s.add(ItemRow(
            id=item.id, title=item.title, category=item.category,
            location_found=item.location_found, found_on=item.found_on,
            private_details=item.private_details, finder_id=item.finder_id,
            owner_student_id=item.owner_student_id, status=item.status.value,
            created_at=item.created_at,
        ))
        self._s.flush()
        return item

    def get(self, item_id: uuid.UUID, for_update: bool = False) -> Item | None:
        row = self._s.get(ItemRow, item_id, with_for_update=for_update, populate_existing=for_update)
        return _to_domain(row) if row else None

    def save(self, item: Item) -> None:
        row = self._s.get(ItemRow, item.id)
        row.status = item.status.value
        row.returned_to = item.returned_to
        row.returned_at = item.returned_at
        self._s.flush()

    def add_photo(self, item_id: uuid.UUID, photo: Photo) -> None:
        self._s.add(ItemPhotoRow(id=photo.id, item_id=item_id, object_key=photo.object_key,
                                 content_type=photo.content_type,
                                 created_at=datetime.now(timezone.utc)))
        self._s.flush()
        self._s.expire(self._s.get(ItemRow, item_id), ["photos"])

    def list_public(self, query: str | None = None, owner_student_id: str | None = None,
                    limit: int | None = None, offset: int = 0) -> list[Item]:
        stmt = select(ItemRow).where(ItemRow.status.in_(_PUBLIC)).order_by(ItemRow.created_at.desc())
        if query:
            like = f"%{query.lower()}%"
            stmt = stmt.where(or_(ItemRow.title.ilike(like), ItemRow.category.ilike(like),
                                  ItemRow.location_found.ilike(like)))
        if owner_student_id:
            stmt = stmt.where(ItemRow.owner_student_id == owner_student_id)
        stmt = stmt.offset(offset).limit(limit)
        return [_to_domain(r) for r in self._s.scalars(stmt)]

    def list_by_finder(self, finder_id: str) -> list[Item]:
        stmt = select(ItemRow).where(ItemRow.finder_id == finder_id).order_by(ItemRow.created_at.desc())
        return [_to_domain(r) for r in self._s.scalars(stmt)]

    def list_all(self) -> list[Item]:
        stmt = select(ItemRow).order_by(ItemRow.created_at.desc())
        return [_to_domain(r) for r in self._s.scalars(stmt)]
