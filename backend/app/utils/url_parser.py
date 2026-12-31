"""Turns every kind of link people copy into the one form the downloader can read."""

import base64
import re
from typing import Literal
from urllib.parse import parse_qs, urlsplit

Platform = Literal["tiktok", "youtube", "vimeo", "instagram"]

_DOMAINS: dict[str, Platform] = {
    "tiktok.com": "tiktok",
    "youtube.com": "youtube",
    "youtu.be": "youtube",
    "youtube-nocookie.com": "youtube",
    "vimeo.com": "vimeo",
    "instagram.com": "instagram",
    "instagr.am": "instagram",
}


def detect_platform(url: str) -> Platform | None:
    """Match on the real hostname, so other addresses can't be fetched through the server."""
    try:
        parts = urlsplit(url.strip())
        host = (parts.hostname or "").lower()
    except ValueError:
        return None
    if parts.scheme not in ("http", "https"):
        return None
    for domain, platform in _DOMAINS.items():
        if host == domain or host.endswith("." + domain):
            return platform
    return None


def video_link(text: str) -> str:
    """The link in a pasted text, in its standard form. Raises ValueError with a message for the person."""
    found = re.search(r"https?://\S+", text, re.IGNORECASE)  # apps can copy a sentence around the link
    link = found[0] if found else f"https://{text.strip()}"
    link = re.sub(r"^https?", lambda scheme: scheme[0].lower(), link, flags=re.IGNORECASE)
    match detect_platform(link):
        case "instagram":
            return _instagram(link)
        case "tiktok":
            return _tiktok(link)
        case "youtube":
            return _youtube(link)
        case "vimeo":
            return link
    raise ValueError("Only TikTok, YouTube, Instagram and Vimeo links are supported.")


def _instagram(link: str) -> str:
    parts = urlsplit(link)
    if parts.hostname == "l.instagram.com":  # a link clicked inside Instagram
        inner = parse_qs(parts.query).get("u", [""])[0]
        if detect_platform(inner) != "instagram" or urlsplit(inner).hostname == "l.instagram.com":
            raise ValueError("This link leaves Instagram. Paste the link of an Instagram post.")
        return _instagram(inner)

    path = parts.path.rstrip("/") + "/"
    if path.startswith("/reels/audio/"):
        raise ValueError("This is the page of a sound. Paste the link of one post or reel.")
    if path.startswith("/share/"):  # forwards to the post; services/instagram.py opens it
        return f"https://www.instagram.com{path}"
    if post := re.match(r"(?:/[\w.]+)?/(p|tv|reels?)/([\w-]+)/", path):
        return f"https://www.instagram.com/{post[1]}/{post[2]}/"
    if short := re.match(r"/s/([\w=-]+)/", path):  # a highlight, for example "highlight:179…" in base64
        try:
            name = base64.urlsafe_b64decode(short[1] + "=" * (-len(short[1]) % 4)).decode()
        except ValueError:
            name = ""
        if highlight := re.fullmatch(r"highlight:(\d+)", name):
            return f"https://www.instagram.com/stories/highlights/{highlight[1]}/"
    if path.startswith("/stories/"):
        return f"https://www.instagram.com{path}"
    raise ValueError("There is no video at this link. Open one post or reel on Instagram and copy its link.")


def _tiktok(link: str) -> str:
    parts = urlsplit(link)
    if parts.hostname in ("vm.tiktok.com", "vt.tiktok.com") and re.fullmatch(r"/\w+/?", parts.path):
        return f"https://{parts.hostname}{parts.path}"
    if short := re.match(r"/t/(\w+)", parts.path):
        return f"https://www.tiktok.com/t/{short[1]}/"
    if video := re.match(
        r"/(?:@([\w.-]*)/(?:video|photo)|share/video|embed(?:/v2)?|player/v1|v)/(\d+)(?:\.html)?/?$", parts.path
    ):
        return f"https://www.tiktok.com/@{video[1] or ''}/video/{video[2]}"
    if re.match(r"/@[\w.-]+/live", parts.path):
        raise ValueError("This is a live stream. Try again when it has ended.")
    raise ValueError("There is no video at this link. Open one video on TikTok and copy its link.")


def _youtube(link: str) -> str:
    parts = urlsplit(link)
    query = parse_qs(parts.query)
    if parts.path == "/attribution_link" and query.get("u", [""])[0].startswith("/watch?"):
        return _youtube(f"https://www.youtube.com{query['u'][0]}")
    if parts.hostname and parts.hostname.endswith("youtu.be"):
        found = re.match(r"/([\w-]{11})(?:/|$)", parts.path)
    elif parts.path.rstrip("/") == "/watch":
        found = re.match(r"([\w-]{11})$", query.get("v", [""])[0])
    else:
        found = re.match(r"/(?:shorts|live|embed|v|e)/([\w-]{11})(?:/|$)", parts.path)
    if found:  # without the playlist it was opened from
        return f"https://www.youtube.com/watch?v={found[1]}"
    if clip := re.match(r"/clip/([\w-]+)", parts.path):
        return f"https://www.youtube.com/clip/{clip[1]}"
    if parts.path.rstrip("/") == "/playlist" and re.fullmatch(r"[\w-]+", query.get("list", [""])[0]):
        return f"https://www.youtube.com/playlist?list={query['list'][0]}"  # gives its first video
    raise ValueError("There is no video at this link. Open one video on YouTube and copy its link.")
