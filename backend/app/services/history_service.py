import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.download_history import DownloadHistory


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
    query = delete(DownloadHistory).where(
        DownloadHistory.id == item_id,
        DownloadHistory.user_id == user_id,
    )
    result = await db.execute(query)
    await db.commit()
    return bool(result.rowcount and result.rowcount > 0)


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
