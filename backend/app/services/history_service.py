import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import AsyncSessionLocal
from app.models.download_history import DownloadHistory
from app.services import storage


async def create_history_entry(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    platform: str,
    original_url: str,
    video_title: str | None,
    thumbnail_url: str | None,
    duration: int | None,
    file_format: str,
    quality: str | None,
    file_size: int | None,
    ip_address: str | None,
    status: str = "completed",
) -> DownloadHistory:
    item = DownloadHistory(
        user_id=user_id,
        platform=platform,
        original_url=original_url,
        video_title=video_title,
        thumbnail_url=thumbnail_url,
        duration=duration,
        format=file_format,
        quality=quality,
        file_size=file_size,
        ip_address=ip_address,
        status=status,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return item


def bucket_key(item_id: uuid.UUID) -> str:
    return f"{storage.DOWNLOADS}{item_id}"


async def store_download(item_id: uuid.UUID, path: Path, filename: str) -> None:
    """Keep a copy in the bucket, so it can be downloaded again from the history."""
    key = bucket_key(item_id)
    if not await storage.store(path, key, filename):
        return
    try:
        async with AsyncSessionLocal() as db:
            found = await db.execute(
                update(DownloadHistory).where(DownloadHistory.id == item_id).values(status="stored")
            )
            await db.commit()
    except Exception:  # without the note in the history, nobody could find the copy
        await storage.delete(key)
        raise
    if not found.rowcount:  # removed from the history in the meantime
        await storage.delete(key)


def stored_until(item: DownloadHistory) -> datetime | None:
    """When the copy in the bucket is deleted. None if there is no copy."""
    if item.status != "stored":
        return None
    until = item.downloaded_at + timedelta(days=settings.R2_KEEP_DAYS or 36500)
    return until if until > datetime.now(UTC) else None


async def list_history_for_user(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    page: int,
    page_size: int,
) -> list[DownloadHistory]:
    offset = (page - 1) * page_size
    query = (
        select(DownloadHistory)
        .where(DownloadHistory.user_id == user_id)
        .order_by(DownloadHistory.downloaded_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(query)
    return list(result.scalars().all())


async def count_history_for_user(db: AsyncSession, *, user_id: uuid.UUID) -> int:
    query = select(func.count(DownloadHistory.id)).where(DownloadHistory.user_id == user_id)
    result = await db.execute(query)
    return int(result.scalar() or 0)


async def delete_history_item_for_user(db: AsyncSession, *, user_id: uuid.UUID, item_id: uuid.UUID) -> bool:
    query = (
        delete(DownloadHistory)
        .where(DownloadHistory.id == item_id, DownloadHistory.user_id == user_id)
        .returning(DownloadHistory.status)
    )
    status = await db.scalar(query)
    await db.commit()
    if status == "stored":
        await storage.delete(bucket_key(item_id))
    return status is not None


async def get_download_stats(db: AsyncSession) -> dict[str, int]:
    today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)

    def of(platform: str):
        return func.count().filter(DownloadHistory.platform == platform)

    row = (
        await db.execute(
            select(
                func.count().label("total_downloads"),
                of("tiktok").label("tiktok_downloads"),
                of("youtube").label("youtube_downloads"),
                of("instagram").label("instagram_downloads"),
                func.count().filter(DownloadHistory.downloaded_at >= today).label("downloads_today"),
            ).select_from(DownloadHistory)
        )
    ).one()
    return dict(row._mapping)
