"""Strategy pattern (GoF) for match scoring (FR4, see docs/adr/0004-strategy-pattern-matching.md).

Each strategy answers one question: "how similar is this found item to the lost one?"
and returns a number from 0.0 to 1.0. The scorer combines the answers using weights.
A new criterion is a new class; the scorer and the service stay unchanged.

Only public item fields are compared. private_details is deliberately not part of
Candidate, so a search can never reveal what staff use to verify ownership (QA2).
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol

DATE_WINDOW_DAYS = 30


@dataclass(frozen=True)
class LostItem:
    """What the owner remembers about the thing they lost."""

    category: str = ""
    location: str = ""
    keywords: str = ""
    lost_on: date | None = None


@dataclass(frozen=True)
class Candidate:
    """Public fields of a found item."""

    title: str
    category: str
    location_found: str
    found_on: date


class MatchStrategy(Protocol):
    name: str
    weight: int
    identifies_item: bool  # False: only improves the ranking, never creates a match alone

    def score(self, lost: LostItem, found: Candidate) -> float: ...


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) > 2}


def _overlap(wanted: str, actual: str) -> float:
    """Share of the wanted words that appear in the actual text."""
    words = _words(wanted)
    return len(words & _words(actual)) / len(words) if words else 0.0


class CategoryStrategy:
    name, weight, identifies_item = "category", 4, True

    def score(self, lost: LostItem, found: Candidate) -> float:
        wanted = lost.category.strip().lower()
        return 1.0 if wanted and wanted == found.category.lower() else 0.0


class KeywordStrategy:
    name, weight, identifies_item = "keywords", 3, True

    def score(self, lost: LostItem, found: Candidate) -> float:
        return _overlap(lost.keywords, found.title)


class LocationStrategy:
    name, weight, identifies_item = "location", 2, True

    def score(self, lost: LostItem, found: Candidate) -> float:
        return _overlap(lost.location, found.location_found)


class DateStrategy:
    """The closer the found date is to the lost date, the better. Found before lost: 0."""

    name, weight, identifies_item = "date", 1, False

    def score(self, lost: LostItem, found: Candidate) -> float:
        if lost.lost_on is None:
            return 0.0
        days = (found.found_on - lost.lost_on).days
        if days < 0 or days > DATE_WINDOW_DAYS:
            return 0.0
        return 1.0 - days / (DATE_WINDOW_DAYS + 1)


DEFAULT_STRATEGIES: tuple[MatchStrategy, ...] = (
    CategoryStrategy(), KeywordStrategy(), LocationStrategy(), DateStrategy(),
)


@dataclass(frozen=True)
class Score:
    value: float
    matched_on: list[str]


class MatchScorer:
    def __init__(self, strategies: Sequence[MatchStrategy] = DEFAULT_STRATEGIES) -> None:
        self._strategies = strategies

    def score(self, lost: LostItem, found: Candidate) -> Score | None:
        """None when nothing that identifies the item matches."""
        parts = [(s, s.score(lost, found)) for s in self._strategies]
        if not any(value > 0 and s.identifies_item for s, value in parts):
            return None
        total = sum(s.weight * value for s, value in parts)
        return Score(round(total, 2), [s.name for s, value in parts if value > 0])
