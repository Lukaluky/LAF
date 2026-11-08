from datetime import date

import pytest

from app.modules.audit.application.service import AuditService
from app.modules.audit.infrastructure.repositories import InMemoryAuditRepository
from app.modules.claims.application.service import ClaimService
from app.modules.claims.infrastructure.memory_repository import InMemoryClaimRepository
from app.modules.items.application.service import ItemService, ReportFoundItem
from app.modules.items.infrastructure.memory_repository import InMemoryItemRepository
from app.modules.notifications.infrastructure.notifiers import FakeNotifier
from app.shared.auth import CurrentUser, Role

FINDER = CurrentUser("finder-1", Role.OWNER)
OWNER = CurrentUser("owner-1", Role.OWNER)
OTHER = CurrentUser("owner-2", Role.OWNER)
STAFF = CurrentUser("staff-1", Role.STAFF)


class World:
    """All services wired with in-memory repositories and a fake notifier (no DB, no email)."""

    def __init__(self) -> None:
        self.item_repo = InMemoryItemRepository()
        self.audit_repo = InMemoryAuditRepository()
        self.notifier = FakeNotifier()
        self.items = ItemService(self.item_repo)
        self.claims = ClaimService(InMemoryClaimRepository(), self.items,
                                   AuditService(self.audit_repo), self.notifier)

    def report_backpack(self):
        return self.items.report_found(FINDER, ReportFoundItem(
            title="Black backpack", category="Bags", location_found="Library, 2nd floor",
            found_on=date(2026, 11, 1), private_details="Blue notebook with initials A.K."))


@pytest.fixture
def world() -> World:
    return World()
