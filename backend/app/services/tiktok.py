import uuid

from app.config import settings
from app.services import ytdlp
from app.utils.cookie_helper import cookie_options

FORMATS = [
    {"id": "mp4_best", "label": "MP4 Best Quality", "format": "mp4", "quality": "best"},
    {"id": "mp3_192", "label": "MP3 Audio (192kbps)", "format": "mp3", "quality": "192"},
]


def _attempts(extra: dict) -> list[dict]:
    cookies = cookie_options("tiktok", settings.TIKTOK_COOKIE_FILE, settings.TIKTOK_COOKIES)
    return [ytdlp.options(**cookies, **extra)]


async def get_tiktok_info(url: str) -> dict:
    return await ytdlp.read(url, "tiktok", _attempts({}), lambda _: FORMATS)


async def download_tiktok(url: str, file_format: str, quality: str, progress_id: uuid.UUID | None = None) -> dict:
    wanted = ytdlp.audio(quality) if file_format == "mp3" else ytdlp.video(quality, "best[ext=mp4]/best")
    return await ytdlp.save(url, "tiktok", _attempts, wanted, progress_id)
