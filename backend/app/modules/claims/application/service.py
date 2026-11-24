"""Claims use cases: submit, approve (handover), reject.

Depends only on public application services / ports of other modules (ADR-001).
"""
from app.modules.audit.application.service import AuditService
from app.modules.claims.application.ports import ClaimRepository
from app.modules.claims.domain.claim import Claim, ClaimStatus
from app.modules.items.application.service import ItemService
from app.modules.items.domain.events import ItemReturned
from app.modules.notifications.application.ports import Notifier
from app.shared.auth import CurrentUser
from app.shared.events import EventBus
from app.shared.errors import NotFound, PermissionDenied


class ClaimService:
    def __init__(self, claims: ClaimRepository, items: ItemService,
                 audit: AuditService, notifier: Notifier, events: EventBus | None = None) -> None:
        self._claims = claims
        self._items = items
        self._audit = audit
        self._notifier = notifier
        self._events = events or EventBus()

    def submit(self, user: CurrentUser, item_id: int, proof: str) -> Claim:
        item = self._items.reserve_for_claim(item_id, user.id)  # AVAILABLE/FLAGGED -> CLAIM_PENDING
        claim = self._claims.add(Claim(item_id=item.id, claimant_id=user.id, proof=proof.strip()))
        self._notifier.send(
            "staff-desk", "New claim to verify",
            f"Claim #{claim.id} for item #{item.id} '{item.title}' is waiting for verification.",
        )
        return claim

    def approve(self, user: CurrentUser, claim_id: int) -> Claim:
        self._require_staff(user, "approve_claim", claim_id)
        claim = self._get(claim_id)
        claim.approve(user.id)
        item = self._items.complete_handover(claim.item_id, claim.claimant_id)  # -> RETURNED
        self._claims.save(claim)
        self._audit.record(user.id, "approve_claim", f"claim:{claim_id}", "allowed")
        self._notifier.send(claim.claimant_id, "Your claim was approved",
                            f"Item #{item.id} '{item.title}' was handed over to you.")
        # Publish only after the handover succeeded: the fact "item returned" is now true.
        self._events.publish(ItemReturned(item_id=item.id, claim_id=claim.id,
                                          owner_id=claim.claimant_id, category=item.category))
        return claim

    def reject(self, user: CurrentUser, claim_id: int, reason: str) -> Claim:
        self._require_staff(user, "reject_claim", claim_id)
        claim = self._get(claim_id)
        claim.reject(user.id, reason)
        self._items.release_claim(claim.item_id)  # CLAIM_PENDING -> AVAILABLE
        self._claims.save(claim)
        self._audit.record(user.id, "reject_claim", f"claim:{claim_id}", "allowed")
        self._notifier.send(claim.claimant_id, "Your claim was rejected", reason)
        return claim

    def list(self, user: CurrentUser, status: ClaimStatus | None = None) -> list[Claim]:
        self._require_staff(user, "list_claims", None)
        return self._claims.list(status)

    def _get(self, claim_id: int) -> Claim:
        claim = self._claims.get(claim_id)
        if claim is None:
            raise NotFound(f"Claim {claim_id} not found")
        return claim

    def _require_staff(self, user: CurrentUser, action: str, claim_id: int | None) -> None:
        if not user.is_staff:
            # QA2: every denied attempt is logged, in the same transaction.
            target = f"claim:{claim_id}" if claim_id is not None else "claims"
            self._audit.record(user.id, action, target, "denied")
            raise PermissionDenied(f"Only staff can {action.replace('_', ' ')}")
