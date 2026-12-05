import json
import threading
import time
from datetime import date

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, func, select

from app.modules.audit.application.service import AuditService
from app.modules.audit.infrastructure.repositories import SqlAlchemyAuditRepository
from app.modules.claims.application.service import ClaimService
from app.modules.claims.infrastructure.sqlalchemy_repository import SqlAlchemyClaimRepository
from app.modules.claims.infrastructure.tables import ClaimRow
from app.modules.items.application.service import ItemService, ReportFoundItem
from app.modules.items.domain.item import Photo
from app.modules.items.infrastructure.photo_storage import InMemoryPhotoStorage
from app.modules.items.infrastructure.sqlalchemy_repository import SqlAlchemyItemRepository
from app.shared.auth import CurrentUser, Role
from app.shared.db import Base, session_scope
from app.shared.errors import InvalidTransition
from app.shared.events import OutboxPublisher, OutboxRow
from app.worker.relay import relay_once

FINDER = CurrentUser("220107137", Role.STUDENT)
STUDENTS = [CurrentUser("220107143", Role.STUDENT), CurrentUser("200107052", Role.STUDENT)]


def _services(session):
    audit = AuditService(SqlAlchemyAuditRepository(session))
    items = ItemService(SqlAlchemyItemRepository(session), OutboxPublisher(session), audit, InMemoryPhotoStorage())
    return items, ClaimService(SqlAlchemyClaimRepository(session), items, audit, OutboxPublisher(session))


def _report_item(factory):
    for s in session_scope(factory):
        items, _ = _services(s)
        item = items.report_found(FINDER, ReportFoundItem(
            title="Laptop", category="electronics", location_found="Block C", found_on=date(2026, 11, 2),
            private_details="Sticker on the lid", owner_student_id="220107143"))
    return item.id


def test_migrations_match_the_models(migrated_url):
    engine = create_engine(migrated_url)
    with engine.connect() as c:
        diff = compare_metadata(MigrationContext.configure(c), Base.metadata)
    engine.dispose()
    assert diff == []


def test_repository_round_trip_keeps_uuid_photos_and_outbox(factory):
    item_id = _report_item(factory)
    for s in session_scope(factory):
        SqlAlchemyItemRepository(s).add_photo(item_id, Photo(object_key="items/a.png", content_type="image/png"))
    with factory() as s:
        item = SqlAlchemyItemRepository(s).get(item_id)
        events = s.scalars(select(OutboxRow).where(OutboxRow.event_type == "item.owner_identified")).all()
    assert item.owner_student_id == "220107143" and [p.object_key for p in item.photos] == ["items/a.png"]
    assert [(e.event_type, e.payload["item_id"]) for e in events] == [("item.owner_identified", str(item_id))]


def test_two_simultaneous_claims_only_one_succeeds(factory):
    """SELECT ... FOR UPDATE on the item: the second claim waits for the first transaction
    and then sees CLAIM_PENDING. Without the lock both would read AVAILABLE and succeed."""
    item_id = _report_item(factory)
    start = threading.Barrier(2)
    results: dict[str, str] = {}

    def claim(user: CurrentUser) -> None:
        start.wait()
        try:
            for s in session_scope(factory):
                _, claims = _services(s)
                claims.submit(user, item_id, "This laptop is mine, sticker on the lid")
                time.sleep(0.5)
            results[user.id] = "ok"
        except InvalidTransition:
            results[user.id] = "rejected"

    threads = [threading.Thread(target=claim, args=(u,)) for u in STUDENTS]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)

    assert sorted(results.values()) == ["ok", "rejected"]
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(ClaimRow)) == 1


class SlowRabbit:
    def __init__(self) -> None:
        self.ids: list[str] = []
        self._lock = threading.Lock()

    def publish(self, routing_key: str, body: bytes, message_id: str) -> None:
        time.sleep(0.01)
        with self._lock:
            self.ids.append(json.loads(body)["id"])


def test_two_relays_publish_every_event_exactly_once(factory):
    for s in session_scope(factory):
        for i in range(40):
            OutboxPublisher(s).publish("claim.submitted", {"n": i})
    rabbit = SlowRabbit()

    def run() -> None:
        while relay_once(factory, rabbit, batch=5):
            pass

    threads = [threading.Thread(target=run) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)

    assert len(rabbit.ids) == 40 and len(set(rabbit.ids)) == 40
    with factory() as s:
        assert s.scalar(select(func.count()).select_from(OutboxRow).where(OutboxRow.published_at.is_(None))) == 0
