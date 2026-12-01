import uuid

from fastapi import APIRouter, Depends, File, Query, UploadFile

from app.dependencies import get_item_service
from app.modules.items.api.schemas import ItemPublicOut, ItemStaffOut, PhotoOut, ReportFoundItemIn
from app.modules.items.application.service import ItemService, ReportFoundItem
from app.modules.items.domain.item import MAX_PHOTO_BYTES, Item
from app.shared.auth import CurrentUser, get_current_user

router = APIRouter(prefix="/items", tags=["items"])
ItemOut = ItemStaffOut | ItemPublicOut


def _view(item: Item, user: CurrentUser, items: ItemService) -> ItemOut:
    out = ItemStaffOut if item.can_manage(user.id, user.is_staff) else ItemPublicOut
    return out.build(item, items.photo_urls(item), user.id)


@router.post("", status_code=201, response_model=ItemOut, summary="Finder reports a found item (FR1)")
def report_found_item(body: ReportFoundItemIn, user: CurrentUser = Depends(get_current_user),
                      items: ItemService = Depends(get_item_service)):
    return _view(items.report_found(user, ReportFoundItem(**body.model_dump())), user, items)


@router.get("", response_model=list[ItemOut], summary="Search found items (FR3)")
def search_items(q: str | None = Query(None, max_length=100), limit: int = Query(50, ge=1, le=100),
                 offset: int = Query(0, ge=0), user: CurrentUser = Depends(get_current_user),
                 items: ItemService = Depends(get_item_service)):
    return [_view(i, user, items) for i in items.search(q, limit, offset)]


@router.get("/for-me", response_model=list[ItemOut], summary="Items found with my student ID")
def items_for_me(user: CurrentUser = Depends(get_current_user),
                 items: ItemService = Depends(get_item_service)):
    return [_view(i, user, items) for i in items.found_for(user)]


@router.get("/reported", response_model=list[ItemOut], summary="Items I reported as found")
def my_reported_items(user: CurrentUser = Depends(get_current_user),
                      items: ItemService = Depends(get_item_service)):
    return [_view(i, user, items) for i in items.reported_by(user)]


@router.get("/{item_id}", response_model=ItemOut)
def get_item(item_id: uuid.UUID, user: CurrentUser = Depends(get_current_user),
             items: ItemService = Depends(get_item_service)):
    return _view(items.get(item_id), user, items)


@router.post("/{item_id}/photos", status_code=201, response_model=PhotoOut,
             summary="Attach a photo (JPEG/PNG/WebP, max 5 MB, max 3 per item)")
async def upload_photo(item_id: uuid.UUID, file: UploadFile = File(...),
                       user: CurrentUser = Depends(get_current_user),
                       items: ItemService = Depends(get_item_service)):
    data = await file.read(MAX_PHOTO_BYTES + 1)
    photo = items.add_photo(user, item_id, data, file.content_type or "")
    return PhotoOut(id=photo.id, url=items.photo_url(photo))
