from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.dependencies import get_audit_service
from app.modules.audit.application.service import AuditService
from app.shared.auth import CurrentUser, get_current_user

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditOut(BaseModel):
    id: int | None
    actor_id: str
    action: str
    target: str
    outcome: str
    at: datetime


@router.get("", response_model=list[AuditOut], summary="Audit log (staff only)")
def list_audit(user: CurrentUser = Depends(get_current_user),
               audit: AuditService = Depends(get_audit_service)):
    return [AuditOut(**e.__dict__) for e in audit.entries(user)]
