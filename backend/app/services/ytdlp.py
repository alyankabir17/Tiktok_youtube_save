"""What every site needs from yt-dlp: safe options, several attempts, and one finished file."""

import asyncio
import logging
import uuid
from collections.abc import Callable, Iterable
from pathlib import Path

import yt_dlp
from yt_dlp.utils import DownloadCancelled

from app.config import settings
from app.services import progress_manager

logger = logging.getLogger(__name__)

settings.temp_path.mkdir(parents=True, exist_ok=True)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
# Only these sites. Others are left out on purpose: a link on an allowed site can lead to any address,
# and yt-dlp's general reader would open it, even one inside this network.
SITES = [r"youtube(?!:consent).*", r"tiktok.*", r"vm\.tiktok", r"instagram.*", r"vimeo.*"]
FILE_TYPES = ("mp4", "mp3", "webm", "mkv", "m4a", "wav", "flac")


def options(**extra) -> dict:
    return {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "socket_timeout": 30,
        "retries": 3,
        "fragment_retries": 3,
        "allowed_extractors": SITES,
        # One link gives one video, also when it was copied from a playlist
        "noplaylist": True,
        "playlist_items": "1",
        "match_filter": _refuse_live,
        "http_headers": {"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
    } | extra


def audio(quality: str) -> dict:
    """Sound only: an MP3 for a bitrate like "320", otherwise the named type."""
    codec = quality if quality in ("m4a", "wav", "flac") else "mp3"
    bitrate = quality if quality.isdigit() else "320"
    return {
        "format": "bestaudio/best",
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": codec, "preferredquality": bitrate}],
    }


def video(quality: str, formats: str = "bestvideo+bestaudio/best") -> dict:
    """The best video, or for a quality like "1080p" the best up to that size."""
    found = {"format": formats, "merge_output_format": "mp4"}
    if quality.endswith("p"):
        found["format_sort"] = [f"res:{quality[:-1]}"]  # counts the short side, so upright videos work too
    return found


def _refuse_live(info: dict, *, incomplete: bool = False) -> str | None:
    return "Live stream" if info.get("is_live") else None  # it would never finish


class TooBig(DownloadCancelled):
    """yt-dlp passes this kind of error on straight away."""

    def __init__(self, size: float):
        limit = settings.MAX_VIDEO_SIZE_MB / 1024
        super().__init__(
            f"This file is too big: about {size / 1024**3:.1f} GB. The limit is {limit:g} GB. Choose a lower quality."
        )


def _limit_size(ydl: yt_dlp.YoutubeDL) -> None:
    """Stop a download that is over MAX_VIDEO_SIZE_MB: at the start when its size is known, otherwise on the way."""
    limit = settings.MAX_VIDEO_SIZE_MB * 1024**2
    finished: list[int] = []  # video and sound can come as two files

    def check(event: dict) -> None:
        so_far = event.get("downloaded_bytes") or 0
        size = sum(finished) + max(so_far, event.get("total_bytes") or 0)
        if size > limit:
            raise TooBig(size)
        if event["status"] == "finished":
            finished.append(event.get("total_bytes") or so_far)

    ydl.add_progress_hook(check)


def extract(url: str, attempts: Iterable[dict], progress_id: uuid.UUID | None = None, download: bool = False) -> dict:
    """Read or download a link, trying each set of options in turn."""
    last_error: Exception | None = None
    for number, attempt in enumerate(attempts, 1):
        try:
            with yt_dlp.YoutubeDL(attempt) as ydl:
                if download:
                    _limit_size(ydl)
                    progress_manager.watch(ydl, progress_id)
                if info := ydl.extract_info(url, download=download):
                    return info
        except TooBig:
            raise  # it is as big with the other options
        except Exception as exc:
            last_error = exc
            logger.warning("Attempt %s failed: %s", number, exc)
    raise last_error or RuntimeError("Nothing was found at this link.")


def _one_video(info: dict) -> dict:
    while "entries" in info:  # a post with several videos, or a whole playlist
        info = next((entry for entry in info["entries"] if entry), None) or {}
    if not info:
        raise RuntimeError("There is no video at this link.")
    if info.get("is_live"):
        raise RuntimeError("This is a live stream. Try again when it has ended.")
    return info


def _title(info: dict, fallback: str) -> str:
    text = info.get("title") or info.get("description") or ""
    return text.split("\n")[0][:100].strip() or fallback


def _duration(info: dict) -> int | None:
    return round(info["duration"]) if info.get("duration") else None


async def read(url: str, platform: str, attempts: Iterable[dict], formats: Callable[[dict], list[dict]]) -> dict:
    """The details to show before downloading."""
    info = _one_video(await asyncio.to_thread(extract, url, attempts))
    return {
        "title": _title(info, "Untitled video"),
        "thumbnail": info.get("thumbnail"),
        "duration": _duration(info),
        "uploader": info.get("channel") or info.get("uploader") or info.get("creator") or info.get("uploader_id"),
        "view_count": info.get("view_count"),
        "formats": formats(info),
        "platform": platform,
    }


async def save(
    url: str, platform: str, attempts: Callable[[dict], Iterable[dict]], extra: dict, progress_id: uuid.UUID | None
) -> dict:
    """Download a link to TEMP_DIR."""
    job_id = str(uuid.uuid4())
    extra = extra | {"outtmpl": str(settings.temp_path / f"{job_id}.%(ext)s")}
    try:
        info = _one_video(await asyncio.to_thread(extract, url, attempts(extra), progress_id, True))
        path = find_file(job_id)
        if path is None:
            raise RuntimeError("The download finished without a file. Try again.")
        if path.stat().st_size > settings.MAX_VIDEO_SIZE_MB * 1024**2:  # turned into a bigger kind, like WAV
            raise TooBig(path.stat().st_size)
    except TooBig:
        for part in settings.temp_path.glob(f"{job_id}.*"):
            part.unlink(missing_ok=True)
        raise
    title = _title(info, f"{platform}-video")
    name = "".join(ch for ch in title if ch.isalnum() or ch in " -_").strip() or f"{platform}-video"
    return {
        "job_id": job_id,
        "filename": f"{name}{path.suffix}",
        "file_size": path.stat().st_size,
        "title": title,
        "thumbnail": info.get("thumbnail"),
        "duration": _duration(info),
    }


def find_file(job_id: str) -> Path | None:
    paths = (settings.temp_path / f"{job_id}.{kind}" for kind in FILE_TYPES)
    return next((path for path in paths if path.is_file()), None)
