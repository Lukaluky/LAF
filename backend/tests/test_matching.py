"""Match suggestions (FR4): success, validation, edge cases and privacy (QA2)."""
from datetime import date, timedelta

import pytest

from app.modules.items.application.service import ReportFoundItem
from app.modules.matching.application.service import MatchingService
from app.modules.matching.domain.strategies import LostItem
from app.shared.errors import BusinessRuleViolation
from tests.conftest import FINDER, OWNER, register


def report(world, title, category, location="Library", found_on=date(2026, 11, 10)):
    return world.items.report_found(FINDER, ReportFoundItem(
        title=title, category=category, location_found=location, found_on=found_on,
        private_details="Serial number SN12345"))


def test_best_match_comes_first_with_reasons(world):
    keys = report(world, "Car keys", "keys", "Block F")
    backpack = report(world, "Black backpack", "bags", "Library, 2nd floor")
    other_bag = report(world, "Red handbag", "bags", "Canteen")

    matches = MatchingService(world.items).suggest(OWNER, LostItem(
        category="Bags", keywords="black backpack", location="library"))

    assert [m.item.id for m in matches] == [backpack.id, other_bag.id]
    assert matches[0].matched_on == ["category", "keywords", "location"]
    assert keys.id not in [m.item.id for m in matches]


@pytest.mark.parametrize("lost", [
    LostItem(),
    LostItem(category="   "),
    LostItem(lost_on=date(2026, 11, 1)),
    LostItem(category="bags", lost_on=date.today() + timedelta(days=1)),
])
def test_empty_or_future_search_is_rejected(world, lost):
    with pytest.raises(BusinessRuleViolation):
        MatchingService(world.items).suggest(OWNER, lost)


def test_at_most_five_suggestions(world):
    for n in range(7):
        report(world, f"Bottle {n}", "bottles")
    assert len(MatchingService(world.items).suggest(OWNER, LostItem(category="bottles"))) == 5


def test_only_claimable_items_of_other_people_are_suggested(world):
    pending = report(world, "Blue bottle", "bottles")
    free = report(world, "Green bottle", "bottles")
    world.claims.submit(OWNER, pending.id, "It has my sticker on the lid")
    matching = MatchingService(world.items)

    assert [m.item.id for m in matching.suggest(OWNER, LostItem(category="bottles"))] == [free.id]
    assert matching.suggest(FINDER, LostItem(category="bottles")) == []


def test_item_found_before_the_loss_gets_no_date_score(world):
    before = report(world, "Phone", "phones", found_on=date(2026, 11, 1))
    after = report(world, "Phone", "phones", found_on=date(2026, 11, 11))

    matches = MatchingService(world.items).suggest(OWNER, LostItem(
        category="phones", lost_on=date(2026, 11, 10)))

    assert [m.item.id for m in matches] == [after.id, before.id]
    assert matches[1].matched_on == ["category"]


def test_private_details_are_never_searched(world):
    report(world, "Laptop", "electronics")
    assert MatchingService(world.items).suggest(OWNER, LostItem(keywords="SN12345")) == []


def test_matches_over_http_need_login_and_hide_private_fields(client):
    finder, owner = register(client, "220107137"), register(client, "220107143")
    client.post("/items", headers=finder, json={
        "title": "Black backpack", "category": "bags", "location_found": "Library",
        "found_on": "2026-11-10", "private_details": "Notebook with initials A.K."})

    assert client.get("/matches?category=bags").status_code == 401
    assert client.get("/matches", headers=owner).status_code == 409
    [match] = client.get("/matches?category=bags", headers=owner).json()
    assert match["matched_on"] == ["category"] and match["item"]["title"] == "Black backpack"
    assert "private_details" not in match["item"] and "finder_id" not in match["item"]
