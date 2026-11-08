import copy
import itertools

from app.modules.claims.domain.claim import Claim, ClaimStatus


class InMemoryClaimRepository:
    def __init__(self) -> None:
        self._rows: dict[int, Claim] = {}
        self._ids = itertools.count(1)

    def add(self, claim: Claim) -> Claim:
        claim.id = next(self._ids)
        self._rows[claim.id] = copy.deepcopy(claim)
        return claim

    def get(self, claim_id: int) -> Claim | None:
        c = self._rows.get(claim_id)
        return copy.deepcopy(c) if c else None

    def save(self, claim: Claim) -> None:
        self._rows[claim.id] = copy.deepcopy(claim)

    def list(self, status: ClaimStatus | None = None) -> list[Claim]:
        return [copy.deepcopy(c) for c in self._rows.values() if status is None or c.status == status]
