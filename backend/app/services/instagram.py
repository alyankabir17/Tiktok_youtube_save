import asyncio
import http.client
import re
import ssl
import uuid
from urllib.parse import quote, urlsplit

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


HOST = "www.instagram.com"
POST = re.compile(r"https://(?:www\.)?instagram\.com/(?:[^/?#]+/)?(?:p|tv|reels?)/[\w-]+")


def _forwards_to(path: str) -> str:
    """Where Instagram sends someone who opens this page. Doesn't go there."""
    connection = http.client.HTTPSConnection(HOST, timeout=15, context=ssl.create_default_context())
    try:
        # A browser gets a page that forwards with JavaScript; a simple program gets a plain redirect
        connection.request("GET", quote(path, safe="/%"), headers={"User-Agent": "Python-urllib"})
        return connection.getresponse().getheader("Location") or ""
    finally:
        connection.close()


async def _open_share_link(url: str) -> str:
    """Turn instagram.com/share/... into the link of the post, which is what yt-dlp can read."""
    path = urlsplit(url).path
    if not path.startswith("/share/"):
        return url
    try:
        target = await asyncio.to_thread(_forwards_to, path)
    except (OSError, http.client.HTTPException) as exc:
        raise RuntimeError("Instagram didn't answer. Try again in a moment.") from exc
    if post := POST.match(target):  # only a post, so this can't lead to any other address
        return post[0] + "/"
    raise RuntimeError("This share link doesn't open a video. Open the post on Instagram and copy its link there.")


def _attempts(extra: dict) -> list[dict]:
    cookies = cookie_options("instagram", settings.INSTAGRAM_COOKIE_FILE, settings.INSTAGRAM_COOKIES)
    plain = ytdlp.options(**extra)
    return [plain | cookies, plain] if cookies else [plain]


async def get_instagram_info(url: str) -> dict:
    return await ytdlp.read(await _open_share_link(url), "instagram", _attempts({}), lambda _: FORMATS)


async def download_instagram(url: str, file_format: str, quality: str, progress_id: uuid.UUID | None = None) -> dict:
    if file_format == "mp3":
        wanted = ytdlp.audio(quality)
    else:
        wanted = ytdlp.video(quality, "best[ext=mp4]/bestvideo+bestaudio/best")
    return await ytdlp.save(await _open_share_link(url), "instagram", _attempts, wanted, progress_id)
