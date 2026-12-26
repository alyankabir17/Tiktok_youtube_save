import re
import uuid

from app.config import settings
from app.services import ytdlp
from app.utils.cookie_helper import cookie_options

HEIGHTS = (2160, 1440, 1080, 720, 480, 360, 240)
MP3 = [
    {"id": f"mp3_{rate}", "label": f"MP3 {rate}kbps", "format": "mp3", "quality": rate} for rate in ("320", "192", "128")
]


def _player_url(url: str) -> str:
    """The player page. Reading vimeo.com/ID itself needs a Vimeo login."""
    pattern = r"vimeo\.com/(?:video/|channels/[^/]+/|groups/[^/]+/videos/)?(\d+)"
    match = re.search(pattern, url)
    return f"https://player.vimeo.com/video/{match[1]}" if match else url


def _attempts(extra: dict) -> list[dict]:
    options = ytdlp.options(**cookie_options("vimeo", settings.VIMEO_COOKIE_FILE), **extra)
    options["http_headers"] = options["http_headers"] | {"Referer": "https://vimeo.com/"}
    return [options]


def _formats(info: dict) -> list[dict]:
    found = {f.get("height") for f in info.get("formats", []) if f.get("vcodec") != "none"}
    videos = [
        {"id": f"mp4_{h}p", "label": f"MP4 {'4K' if h == 2160 else f'{h}p'}", "format": "mp4", "quality": f"{h}p"}
        for h in HEIGHTS
        if h in found
    ]
    return (videos or [{"id": "mp4_best", "label": "MP4 Best Quality", "format": "mp4", "quality": "best"}]) + MP3


async def get_vimeo_info(url: str) -> dict:
    return await ytdlp.read(_player_url(url), "vimeo", _attempts({}), _formats)


async def download_vimeo(url: str, file_format: str, quality: str, progress_id: uuid.UUID | None = None) -> dict:
    wanted = ytdlp.audio(quality) if file_format == "mp3" else ytdlp.video(quality)
    return await ytdlp.save(_player_url(url), "vimeo", _attempts, wanted, progress_id)
