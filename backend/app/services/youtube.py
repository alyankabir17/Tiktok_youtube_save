import random
import uuid

from app.config import settings
from app.services import ytdlp
from app.utils.cookie_helper import cookie_options

# Tried in order. The first two can use tokens from the POT provider, which
# YouTube asks for more and more often; the others are fallbacks.
STRATEGIES = [
    {"use_cookies": False, "player_clients": None},
    {"use_cookies": False, "player_clients": ["mweb"]},
    {"use_cookies": False, "player_clients": ["android_vr", "android"]},
    {"use_cookies": True, "player_clients": None},
    {"use_cookies": False, "player_clients": ["ios"]},
]
QUALITIES = {
    4320: "8K Ultra HD",
    2160: "4K Ultra HD",
    1440: "2K Quad HD (1440p)",
    1080: "1080p Full HD",
    720: "720p HD",
    480: "480p SD",
    360: "360p Standard",
}
AUDIO = [
    {"id": "mp3_320", "label": "MP3 Audio (320kbps High Quality)", "format": "mp3", "quality": "320"},
    {"id": "mp3_192", "label": "MP3 Audio (192kbps Standard)", "format": "mp3", "quality": "192"},
    {"id": "m4a_best", "label": "M4A AAC Audio", "format": "mp3", "quality": "m4a"},
    {"id": "wav_best", "label": "WAV Lossless Audio", "format": "mp3", "quality": "wav"},
    {"id": "flac_best", "label": "FLAC Lossless Audio", "format": "mp3", "quality": "flac"},
]


def _proxy() -> str | None:
    listed = settings.YOUTUBE_PROXY or settings.HTTP_PROXY or settings.HTTPS_PROXY or ""
    proxies = [p.strip() for p in listed.replace("\n", ",").split(",") if p.strip()]
    if not proxies:
        return None
    chosen = random.choice(proxies)  # noqa: S311  only spreads the load
    login, at, host = chosen.partition("@")
    if at and "p.webshare.io" in host and "-rotate" not in login:  # Webshare changes the address for "user-rotate"
        user, _, password = login.rpartition(":")
        chosen = f"{user}-rotate:{password}@{host}"
    return chosen


def attempts(extra: dict) -> list[dict]:
    """Options for each strategy, with the cookie one first when there are cookies.

    Once YouTube distrusts a connection, attempts without cookies only fail and add to the distrust.
    """
    cookies = cookie_options("youtube", settings.YOUTUBE_COOKIE_FILE, settings.YOUTUBE_COOKIES)
    ordered = sorted(STRATEGIES, key=lambda s: not s["use_cookies"]) if cookies else STRATEGIES
    return [
        _options(strategy["player_clients"]) | (cookies if strategy["use_cookies"] else {}) | extra
        for strategy in ordered
    ]


def _options(player_clients: list[str] | None) -> dict:
    # Solves YouTube's JavaScript challenges: Deno in Docker, Node on a laptop
    options = ytdlp.options(js_runtimes={"deno": {}, "node": {}}, extractor_args={})
    if settings.POT_PROVIDER_URL:
        options["extractor_args"]["youtubepot-bgutilhttp"] = {"base_url": [settings.POT_PROVIDER_URL]}
    if player_clients:
        options["extractor_args"]["youtube"] = {"player_client": player_clients}
        if settings.YOUTUBE_PO_TOKEN:
            options["extractor_args"]["youtube"]["po_token"] = [settings.YOUTUBE_PO_TOKEN.strip()]
    if proxy := _proxy():
        options["proxy"] = proxy
    return options


def _formats(info: dict) -> list[dict]:
    """The qualities this video really has."""
    found = set()
    for item in info.get("formats", []):
        width, height = item.get("width"), item.get("height")
        if width and height:
            # YouTube's names fit a 16:9 frame: a wide 1920×800 film is "1080p", and so is an upright 1080×1920
            found.add(max(min(width, height), max(width, height) * 9 / 16))
    videos = [
        {"id": f"mp4_{size}p", "label": f"MP4 {label}", "format": "mp4", "quality": f"{size}p"}
        for size, label in QUALITIES.items()
        if any(abs(size - real) <= 8 for real in found)
    ]
    return (videos or [{"id": "mp4_best", "label": "MP4 Best Quality", "format": "mp4", "quality": "best"}]) + AUDIO


async def get_youtube_info(url: str) -> dict:
    return await ytdlp.read(url, "youtube", attempts({}), _formats)


async def download_youtube(url: str, file_format: str, quality: str, progress_id: uuid.UUID | None = None) -> dict:
    wanted = ytdlp.audio(quality) if file_format == "mp3" else ytdlp.video(quality)
    return await ytdlp.save(url, "youtube", attempts, wanted, progress_id)
