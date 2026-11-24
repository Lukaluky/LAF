from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.modules.audit.application.service import AuditService
from app.modules.audit.infrastructure.repositories import InMemoryAuditRepository
from app.modules.claims.application.service import ClaimService
from app.modules.claims.infrastructure.memory_repository import InMemoryClaimRepository
from app.modules.items.application.service import ItemService, ReportFoundItem
from app.modules.items.infrastructure.memory_repository import InMemoryItemRepository
from app.modules.items.infrastructure.photo_storage import InMemoryPhotoStorage
from app.shared.auth import CurrentUser, Role
from app.shared.events import FakePublisher

FINDER = CurrentUser("220107137", Role.STUDENT)
OWNER = CurrentUser("220107143", Role.STUDENT)
OTHER = CurrentUser("200107052", Role.STUDENT)
STAFF = CurrentUser("staff", Role.STAFF)


class World:
    """All services wired with in-memory fakes: no database, broker, storage or email."""

    def __init__(self) -> None:
        self.item_repo = InMemoryItemRepository()
        self.audit_repo = InMemoryAuditRepository()
        self.events = FakePublisher()
        self.storage = InMemoryPhotoStorage()
        audit = AuditService(self.audit_repo)
        self.items = ItemService(self.item_repo, self.events, audit, self.storage)
        self.claims = ClaimService(InMemoryClaimRepository(), self.items, audit, self.events)

    def report_backpack(self, owner_student_id: str | None = None):
        return self.items.report_found(FINDER, ReportFoundItem(
            title="Black backpack", category="Bags", location_found="Library, 2nd floor",
            found_on=date(2026, 11, 1), private_details="Blue notebook with initials A.K.",
            owner_student_id=owner_student_id))


@pytest.fixture
def world() -> World:
    return World()


@pytest.fixture
def client():
    with TestClient(create_app("sqlite://", InMemoryPhotoStorage())) as c:
        yield c


def register(client: TestClient, student_id: str, password: str = "password123") -> dict:
    r = client.post("/auth/register", json={"student_id": student_id, "full_name": "Test Student",
                                            "password": password})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def login(client: TestClient, student_id: str, password: str) -> dict:
    r = client.post("/auth/login", json={"student_id": student_id, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
