from datetime import date

from fastapi import APIRouter, Depends, Query

from app.dependencies import get_item_service, get_matching_service
from app.modules.items.api.schemas import ItemPublicOut
from app.modules.items.application.service import ItemService
from app.modules.matching.api.schemas import MatchOut
from app.modules.matching.application.service import MatchingService
from app.modules.matching.domain.strategies import LostItem
from app.shared.auth import CurrentUser, get_current_user

router = APIRouter(prefix="/matches", tags=["matching"])


@router.get("", response_model=list[MatchOut], summary="Suggest found items for a lost one (FR4)")
def suggest_matches(category: str = Query("", max_length=40), location: str = Query("", max_length=120),
                    keywords: str = Query("", max_length=120), lost_on: date | None = None,
                    user: CurrentUser = Depends(get_current_user),
                    matching: MatchingService = Depends(get_matching_service),
                    items: ItemService = Depends(get_item_service)):
    lost = LostItem(category=category, location=location, keywords=keywords, lost_on=lost_on)
    return [MatchOut(score=m.score, matched_on=m.matched_on,
                     item=ItemPublicOut.build(m.item, items.photo_urls(m.item), user.id))
            for m in matching.suggest(user, lost)]
