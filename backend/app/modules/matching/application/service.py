"""Public application service of the matching module (FR4).

Reads items only through the items module's public service (ADR-001).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.modules.items.application.service import ItemService
from app.modules.items.domain.item import Item
from app.modules.matching.domain.strategies import Candidate, LostItem, MatchScorer
from app.shared.auth import CurrentUser
from app.shared.errors import BusinessRuleViolation

MAX_MATCHES = 5


@dataclass(frozen=True)
class Match:
    item: Item
    score: float
    matched_on: list[str]


class MatchingService:
    def __init__(self, items: ItemService, scorer: MatchScorer | None = None) -> None:
        self._items = items
        self._scorer = scorer or MatchScorer()

    def suggest(self, user: CurrentUser, lost: LostItem) -> list[Match]:
        """Up to 5 found items the user could claim, best first."""
        if not any(text.strip() for text in (lost.category, lost.location, lost.keywords)):
            raise BusinessRuleViolation("Give at least a category, a location or keywords")
        if lost.lost_on and lost.lost_on > date.today():
            raise BusinessRuleViolation("lost_on cannot be in the future")
        matches = []
        for item in self._items.search():
            if not item.state.claimable or item.finder_id == user.id:
                continue
            score = self._scorer.score(lost, Candidate(
                item.title, item.category, item.location_found, item.found_on))
            if score:
                matches.append(Match(item, score.value, score.matched_on))
        # search() returns newest first and sort() is stable, so equal scores stay newest first
        matches.sort(key=lambda m: m.score, reverse=True)
        return matches[:MAX_MATCHES]
