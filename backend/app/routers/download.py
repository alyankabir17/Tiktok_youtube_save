import logging
import shutil
import uuid
from urllib.parse import quote

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.middleware.rate_limiter import check_rate_limit
from app.models.schemas import (
    DownloadInfoRequest,
    DownloadProgressResponse,
    DownloadStartRequest,
    DownloadStartResponse,
    DownloadStatsResponse,
    VideoInfoResponse,
)
from app.models.user import User
from app.services import progress_manager, ytdlp
from app.services.history_service import create_history_entry, get_download_stats, store_download
from app.services.instagram import download_instagram, get_instagram_info
from app.services.tiktok import download_tiktok, get_tiktok_info
from app.services.vimeo import download_vimeo, get_vimeo_info
from app.services.youtube import download_youtube, get_youtube_info
from app.utils.dependencies import get_user_if_reachable
from app.utils.errors import clean_error_message
from app.utils.url_parser import detect_platform

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/download", tags=["download"])

MIN_FREE_BYTES = 2 * 1024**3


@router.post("/info", response_model=VideoInfoResponse, dependencies=[Depends(check_rate_limit)])
async def get_video_info(payload: DownloadInfoRequest):
    try:
        match detect_platform(payload.url):
            case "tiktok":
                return await get_tiktok_info(payload.url)
            case "youtube":
                return await get_youtube_info(payload.url)
            case "instagram":
                return await get_instagram_info(payload.url)
            case _:
                return await get_vimeo_info(payload.url)
    except Exception as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, clean_error_message(exc)) from exc


@router.post("/start", response_model=DownloadStartResponse, dependencies=[Depends(check_rate_limit)])
async def start_download(
    payload: DownloadStartRequest,
    request: Request,
    background: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_user_if_reachable),
):
    if shutil.disk_usage(settings.temp_path).free < MIN_FREE_BYTES:
        raise HTTPException(status.HTTP_507_INSUFFICIENT_STORAGE, "The server is out of disk space. Try again later.")
    if user:
        await db.commit()  # don't hold a database connection for the minutes a download can take

    platform = detect_platform(payload.url)
    wanted = (payload.url, payload.format, payload.quality, payload.progress_id)
    progress_manager.start(payload.progress_id)
    try:
        match platform:
            case "tiktok":
                result = await download_tiktok(*wanted)
            case "youtube":
                result = await download_youtube(*wanted)
            case "instagram":
                result = await download_instagram(*wanted)
            case _:
                result = await download_vimeo(*wanted)
    except Exception as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, clean_error_message(exc)) from exc
    finally:
        progress_manager.finish(payload.progress_id)

    if user:
        try:
            item = await create_history_entry(
                db,
                user_id=user.id,
                platform=platform,
                original_url=payload.url,
                video_title=result["title"],
                thumbnail_url=result["thumbnail"],
                duration=result["duration"],
                file_format=payload.format,
                quality=payload.quality,
                file_size=result["file_size"],
                ip_address=request.client.host if request.client else None,
            )
            if path := ytdlp.find_file(result["job_id"]):  # after the answer, so nobody waits for it
                background.add_task(store_download, item.id, path, result["filename"])
        except Exception:  # the file is ready, so a lost database connection must not take it away
            logger.warning("Could not add a download to the history", exc_info=True)

    link = request.url_for("serve_file", job_id=result["job_id"])
    return DownloadStartResponse(**result, download_url=f"{link}?filename={quote(result['filename'])}")


@router.get("/progress/{progress_id}", response_model=DownloadProgressResponse)
async def download_progress(progress_id: uuid.UUID):
    """How a running download is going. "starting" until there is something to report."""
    return progress_manager.get(progress_id) or DownloadProgressResponse()


@router.get("/file/{job_id}", name="serve_file")
async def serve_file(job_id: uuid.UUID, filename: str = "") -> FileResponse:
    path = ytdlp.find_file(str(job_id))
    if path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "File not found or expired")
    safe_name = "".join(ch for ch in filename if ch.isalnum() or ch in ".-_ ").strip()
    return FileResponse(path, media_type="application/octet-stream", filename=safe_name or f"video{path.suffix}")


@router.get("/stats", response_model=DownloadStatsResponse)
async def download_stats(db: AsyncSession = Depends(get_db)):
    return await get_download_stats(db)
