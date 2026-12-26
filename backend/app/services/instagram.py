import uuid

from app.config import settings
from app.services import ytdlp
from app.utils.cookie_helper import cookie_options

FORMATS = [
    {"id": "mp4_best", "label": "MP4 HD (Best Quality)", "format": "mp4", "quality": "best"},
    {"id": "mp4_1080p", "label": "MP4 1080p Full HD", "format": "mp4", "quality": "1080p"},
    {"id": "mp4_720p", "label": "MP4 720p HD", "format": "mp4", "quality": "720p"},
    {"id": "mp3_320", "label": "MP3 Audio (320kbps)", "format": "mp3", "quality": "320"},
    {"id": "mp3_192", "label": "MP3 Audio (192kbps)", "format": "mp3", "quality": "192"},
]


def _attempts(extra: dict) -> list[dict]:
    cookies = cookie_options("instagram", settings.INSTAGRAM_COOKIE_FILE, settings.INSTAGRAM_COOKIES)
    plain = ytdlp.options(**extra)
    return [plain | cookies, plain] if cookies else [plain]


async def get_instagram_info(url: str) -> dict:
    return await ytdlp.read(url, "instagram", _attempts({}), lambda _: FORMATS)


async def download_instagram(url: str, file_format: str, quality: str, progress_id: uuid.UUID | None = None) -> dict:
    if file_format == "mp3":
        wanted = ytdlp.audio(quality)
    else:
        wanted = ytdlp.video(quality, "best[ext=mp4]/bestvideo+bestaudio/best")
    return await ytdlp.save(url, "instagram", _attempts, wanted, progress_id)
