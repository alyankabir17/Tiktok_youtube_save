"""Finds songs on a YouTube channel or playlist and downloads them for remixing."""

import asyncio
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from app.services import youtube, ytdlp
from app.utils.url_parser import detect_platform

SCAN_LIMIT = 300
MAX_SONG_SECONDS = 30 * 60
MIN_FREE_BYTES = 2 * 1024**3
# H.264 with AAC plays in every browser and is quick to decode when rendering
SONG_FORMAT = "bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=1080]+ba/b/ba"


def normalize_source(value: str) -> str:
    """Accept @handle, or a channel, playlist or video link, and return the link to read."""
    text = value.strip()
    if re.fullmatch(r"@[\w.\-]{2,}", text):
        text = f"https://www.youtube.com/{text}"
    elif "://" not in text:
        text = f"https://{text}"
    if detect_platform(text) != "youtube":
        raise ValueError("Paste a YouTube channel, playlist or video link, or a @handle.")

    parts = urlsplit(text)
    path = parts.path.rstrip("/")
    if re.fullmatch(r"/(@[^/]+|channel/[^/]+|c/[^/]+|user/[^/]+)(/featured)?", path):
        return f"https://www.youtube.com{path.removesuffix('/featured')}/videos"
    query = parse_qs(parts.query)
    if path == "/watch" and query.get("v"):  # ignore the mix or playlist a video was opened from
        return f"https://www.youtube.com/watch?v={query['v'][0]}"
    return text


async def scan(source: str) -> list[dict]:
    url = normalize_source(source)
    options = {"extract_flat": "in_playlist", "playlist_items": f"1:{SCAN_LIMIT}"}
    info = await asyncio.to_thread(ytdlp.extract, url, youtube.attempts(options))
    channel = info.get("channel") or info.get("uploader")
    entries = info["entries"] if "entries" in info else [info]
    return [
        {
            "youtube_id": e["id"],
            "title": e.get("title") or "Untitled",
            "channel": e.get("channel") or e.get("uploader") or channel,
            "duration_seconds": e.get("duration"),
        }
        for e in entries
        if e and re.fullmatch(r"[\w\-]{11}", e.get("id") or "")
    ]


async def download_song(youtube_id: str, target: Path, on_progress: Callable[[int], None]) -> dict:
    """Download one song to target (an .mp4 path) and return its YouTube details."""
    folder = target.parent
    folder.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(folder).free < MIN_FREE_BYTES:
        raise RuntimeError("Less than 2 GB of disk space is left. Free some space and try again.")

    def too_long(info: dict, *, incomplete: bool = False) -> str | None:
        if (info.get("duration") or 0) > MAX_SONG_SECONDS:
            return "Longer than 30 minutes"
        return "Live streams can't be imported" if info.get("is_live") else None

    def hook(event: dict) -> None:
        total = event.get("total_bytes") or event.get("total_bytes_estimate")
        if event.get("status") == "downloading" and total:
            on_progress(min(99, int((event.get("downloaded_bytes") or 0) / total * 100)))

    options = {
        "outtmpl": str(folder / f"{target.stem}.%(ext)s"),
        "format": SONG_FORMAT,
        "merge_output_format": "mp4",
        "match_filter": too_long,
        "progress_hooks": [hook],
    }
    url = f"https://www.youtube.com/watch?v={youtube_id}"
    info = await asyncio.to_thread(ytdlp.extract, url, youtube.attempts(options), download=True)
    if reason := too_long(info):
        raise RuntimeError(f"{reason}, so this one can't be imported.")

    saved = next(
        (p for p in folder.glob(f"{target.stem}.*") if p.suffix in {".mp4", ".mkv", ".webm", ".m4a"}), None
    )
    if saved is None:
        raise RuntimeError("The download finished without a file. Try again.")
    if saved != target:
        saved.replace(target)
    return info
