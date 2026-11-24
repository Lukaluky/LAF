"""Domain events of the items module.

An event is a fact that has ALREADY happened (past tense), not a request to do
something. Consumers react to it; they cannot refuse it.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class ItemReturned:
    """A found item was handed over to its owner (claim approved, item is now RETURNED)."""

    item_id: int
    claim_id: int
    owner_id: str
    category: str  # small piece of data the return-statistics consumer needs
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
