from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.claims.domain.claim import Claim, ClaimStatus
from app.modules.claims.infrastructure.tables import ClaimRow


def _to_domain(r: ClaimRow) -> Claim:
    return Claim(id=r.id, item_id=r.item_id, claimant_id=r.claimant_id, proof=r.proof,
                 status=ClaimStatus(r.status), decided_by=r.decided_by, decided_at=r.decided_at,
                 reject_reason=r.reject_reason, created_at=r.created_at)


class SqlAlchemyClaimRepository:
    def __init__(self, session: Session) -> None:
        self._s = session

    def add(self, claim: Claim) -> Claim:
        row = ClaimRow(item_id=claim.item_id, claimant_id=claim.claimant_id, proof=claim.proof,
                       status=claim.status.value, created_at=claim.created_at)
        self._s.add(row)
        self._s.flush()
        claim.id = row.id
        return claim

    def get(self, claim_id: int) -> Claim | None:
        row = self._s.get(ClaimRow, claim_id)
        return _to_domain(row) if row else None

    def save(self, claim: Claim) -> None:
        row = self._s.get(ClaimRow, claim.id)
        row.status = claim.status.value
        row.decided_by = claim.decided_by
        row.decided_at = claim.decided_at
        row.reject_reason = claim.reject_reason
        self._s.flush()

    def list(self, status: ClaimStatus | None = None) -> list[Claim]:
        stmt = select(ClaimRow).order_by(ClaimRow.id)
        if status:
            stmt = stmt.where(ClaimRow.status == status.value)
        return [_to_domain(r) for r in self._s.scalars(stmt)]
