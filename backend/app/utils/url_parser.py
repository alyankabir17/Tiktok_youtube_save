from typing import Literal
from urllib.parse import urlsplit

Platform = Literal["tiktok", "youtube", "vimeo", "instagram"]

_DOMAINS: dict[str, Platform] = {
    "tiktok.com": "tiktok",
    "youtube.com": "youtube",
    "youtu.be": "youtube",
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
