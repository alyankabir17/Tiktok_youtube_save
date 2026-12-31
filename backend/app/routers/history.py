import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.download_history import DownloadHistory
from app.models.schemas import HistoryItemResponse, HistoryListResponse
from app.models.user import User
from app.services.history_service import (
    bucket_key,
    count_history_for_user,
    delete_history_item_for_user,
    list_history_for_user,
    stored_until,
)
from app.services.storage import DOWNLOADS
from app.utils.dependencies import get_current_user
from app.utils.media_response import bucket_response, read_media_token, sign_media

router = APIRouter(prefix="/api/history", tags=["history"])


def _item_response(item: DownloadHistory) -> HistoryItemResponse:
    result = HistoryItemResponse.model_validate(item, from_attributes=True)
    if until := stored_until(item):
        result.expires_at = until
        result.download_url = f"/api/history/file/{sign_media(bucket_key(item.id), '')}"
    return result


@router.get("", response_model=HistoryListResponse)
async def list_history(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> HistoryListResponse:
    items = await list_history_for_user(db, user_id=user.id, page=page, page_size=page_size)
    total = await count_history_for_user(db, user_id=user.id)

    return HistoryListResponse(items=[_item_response(item) for item in items], total=total, page=page, page_size=page_size)


@router.get("/file/{token}")
async def get_stored_file(token: str):
    key, _ = read_media_token(token)
    if not key.startswith(DOWNLOADS):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found")
    return await bucket_response(key)


@router.delete("/{item_id}")
async def delete_history_item(
    item_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, bool]:
    deleted = await delete_history_item_for_user(db, user_id=user.id, item_id=item_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="History item not found")
    return {"success": True}
