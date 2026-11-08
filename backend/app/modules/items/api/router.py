from fastapi import APIRouter, Depends

from app.dependencies import get_item_service
from app.modules.items.api.schemas import ItemPublicOut, ItemStaffOut, ReportFoundItemIn
from app.modules.items.application.service import ItemService, ReportFoundItem
from app.shared.auth import CurrentUser, get_current_user

router = APIRouter(prefix="/items", tags=["items"])


def _view(item, user: CurrentUser):
    return ItemStaffOut.from_domain(item) if user.is_staff else ItemPublicOut.from_domain(item)


@router.post("", status_code=201, response_model=ItemStaffOut | ItemPublicOut,
             summary="Finder reports a found item (FR1)")
def report_found_item(body: ReportFoundItemIn, user: CurrentUser = Depends(get_current_user),
                      items: ItemService = Depends(get_item_service)):
    item = items.report_found(user, ReportFoundItem(**body.model_dump()))
    return _view(item, user)


@router.get("", response_model=list[ItemStaffOut | ItemPublicOut], summary="Search found items (FR3)")
def search_items(q: str | None = None, user: CurrentUser = Depends(get_current_user),
                 items: ItemService = Depends(get_item_service)):
    return [_view(i, user) for i in items.search(q)]


@router.get("/{item_id}", response_model=ItemStaffOut | ItemPublicOut)
def get_item(item_id: int, user: CurrentUser = Depends(get_current_user),
             items: ItemService = Depends(get_item_service)):
    return _view(items.get(item_id), user)
