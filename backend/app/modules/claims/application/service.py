"""Claims use cases: submit, approve (handover), reject.

Depends only on public application services of other modules (ADR-001).
Notifications are published as domain events (ADR-003).
"""
from __future__ import annotations

import uuid

from app.modules.audit.application.service import AuditService
from app.modules.claims.application.ports import ClaimRepository
from app.modules.claims.domain.claim import Claim, ClaimStatus
from app.modules.items.application.service import ItemService
from app.modules.items.domain.item import Item
from app.shared.auth import CurrentUser
from app.shared.errors import NotFound, PermissionDenied
from app.shared.events import CLAIM_APPROVED, CLAIM_REJECTED, CLAIM_SUBMITTED, EventPublisher


class ClaimService:
    def __init__(self, claims: ClaimRepository, items: ItemService,
                 audit: AuditService, events: EventPublisher) -> None:
        self._claims = claims
        self._items = items
        self._audit = audit
        self._events = events

    def submit(self, user: CurrentUser, item_id: uuid.UUID, proof: str) -> Claim:
        item = self._items.reserve_for_claim(item_id, user.id)
        claim = self._claims.add(Claim(item_id=item.id, claimant_id=user.id, proof=proof.strip()))
        self._publish(CLAIM_SUBMITTED, claim, item)
        return claim

    def approve(self, user: CurrentUser, claim_id: uuid.UUID) -> Claim:
        self._require_staff(user, "approve_claim", claim_id)
        claim = self._get(claim_id)
        claim.approve(user.id)
        item = self._items.complete_handover(claim.item_id, claim.claimant_id)
        self._claims.save(claim)
        self._audit.record(user.id, "approve_claim", f"claim:{claim_id}", "allowed")
        self._publish(CLAIM_APPROVED, claim, item)
        return claim

    def reject(self, user: CurrentUser, claim_id: uuid.UUID, reason: str) -> Claim:
        self._require_staff(user, "reject_claim", claim_id)
        claim = self._get(claim_id)
        claim.reject(user.id, reason)
        item = self._items.release_claim(claim.item_id)
        self._claims.save(claim)
        self._audit.record(user.id, "reject_claim", f"claim:{claim_id}", "allowed")
        self._publish(CLAIM_REJECTED, claim, item, reason=reason)
        return claim

    def list(self, user: CurrentUser, status: ClaimStatus | None = None) -> list[Claim]:
        self._require_staff(user, "list_claims", None)
        return self._claims.list(status)

    def mine(self, user: CurrentUser) -> list[Claim]:
        return self._claims.list(claimant_id=user.id)

    def _publish(self, event_type: str, claim: Claim, item: Item, **extra: str) -> None:
        self._events.publish(event_type, {
            "claim_id": str(claim.id), "item_id": str(item.id), "item_title": item.title,
            "location_found": item.location_found, "claimant_id": claim.claimant_id, **extra,
        })

    def _get(self, claim_id: uuid.UUID) -> Claim:
        claim = self._claims.get(claim_id)
        if claim is None:
            raise NotFound(f"Claim {claim_id} not found")
        return claim

    def _require_staff(self, user: CurrentUser, action: str, claim_id: uuid.UUID | None) -> None:
        if not user.is_staff:
            target = f"claim:{claim_id}" if claim_id is not None else "claims"
            self._audit.record(user.id, action, target, "denied")
            raise PermissionDenied(f"Only staff can {action.replace('_', ' ')}")
