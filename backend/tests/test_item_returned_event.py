"""Week 13: ItemReturned event -> return-statistics consumer (idempotent)."""
from app.modules.claims.application.service import ClaimService
from app.modules.claims.domain.claim import ClaimStatus
from app.modules.claims.infrastructure.memory_repository import InMemoryClaimRepository
from app.modules.audit.application.service import AuditService
from app.modules.items.domain.events import ItemReturned
from app.modules.items.domain.states import ItemStatus
from app.modules.reports.application.return_stats import ReturnStatisticsHandler
from app.modules.reports.infrastructure.repositories import InMemoryReturnStatsRepository
from app.shared.events import EventBus
from tests.conftest import OWNER, STAFF


def _wire_events(world):
    """Same in-memory World, plus an event bus with the return-statistics consumer subscribed."""
    bus = EventBus()
    stats_repo = InMemoryReturnStatsRepository()
    bus.subscribe(ItemReturned, ReturnStatisticsHandler(stats_repo).handle)
    world.claims = ClaimService(InMemoryClaimRepository(), world.items,
                                AuditService(world.audit_repo), world.notifier, events=bus)
    return bus, stats_repo


def test_approved_claim_publishes_item_returned_and_updates_statistics(world):
    bus, stats_repo = _wire_events(world)
    item = world.report_backpack()
    claim = world.claims.submit(OWNER, item.id, "Blue notebook with initials A.K.")

    approved = world.claims.approve(STAFF, claim.id)

    # 1. main operation succeeded
    assert approved.status is ClaimStatus.APPROVED
    assert world.items.get(item.id).status is ItemStatus.RETURNED
    # 2. exactly one ItemReturned event was published, about this item and claim
    assert len(bus.published) == 1
    event = bus.published[0]
    assert isinstance(event, ItemReturned)
    assert (event.item_id, event.claim_id, event.owner_id, event.category) == \
        (item.id, claim.id, OWNER.id, "bags")
    assert event.event_id and event.occurred_at
    # 3. consumer effect: the statistic counts one returned bag
    [stat] = stats_repo.list()
    assert (stat.category, stat.returned_count) == ("bags", 1)
    assert stats_repo.processed == {event.event_id}


def test_same_event_delivered_twice_is_counted_once(world):
    bus, stats_repo = _wire_events(world)
    item = world.report_backpack()
    claim = world.claims.submit(OWNER, item.id, "Blue notebook with initials A.K.")
    world.claims.approve(STAFF, claim.id)
    event = bus.published[0]

    bus.publish(event)  # duplicate delivery of the very same event (same event_id)
    bus.publish(event)

    [stat] = stats_repo.list()
    assert stat.returned_count == 1  # effect happened only once
    assert stats_repo.processed == {event.event_id}
