from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.dependencies import get_return_statistics
from app.modules.reports.application.return_stats import ReturnStatisticsHandler
from app.shared.auth import CurrentUser, get_current_user

router = APIRouter(prefix="/reports", tags=["reports"])


class ReturnStatOut(BaseModel):
    category: str
    returned_count: int
    last_returned_at: datetime


@router.get("/returns", response_model=list[ReturnStatOut],
            summary="Returned items per category (staff only), built from ItemReturned events")
def return_statistics(user: CurrentUser = Depends(get_current_user),
                      stats: ReturnStatisticsHandler = Depends(get_return_statistics)):
    return [ReturnStatOut(**s.__dict__) for s in stats.statistics(user)]
