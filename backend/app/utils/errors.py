import logging
import re

from yt_dlp.utils import YoutubeDLError

logger = logging.getLogger(__name__)

GENERIC = "An error occurred while processing the video. Please check the link and try again."

KNOWN = [
    (
        ("ip address is blocked",),
        "TikTok doesn't show this video to our server. It may be private, removed, or limited to some countries.",
    ),
    (("private video", "is private", "empty media response"), "This video is private, restricted, or requires login."),
    (
        ("not a bot",),
        "YouTube is blocking downloads from this connection for now. "
        "Export fresh YouTube cookies to cookies.txt, then try again.",
    ),
    (
        ("sign in to confirm", "please sign in", "need to log in", "login required", "401: unauthorized"),
        "This video requires authentication or sign-in.",
    ),
    (
        ("requested format is not available",),
        "The requested quality or format is not available for this video.",
    ),
    (
        ("video unavailable", "post unavailable", "not found", "does not exist"),
        "The video is unavailable or has been removed.",
    ),
    (("drm protected",), "This video is copy-protected, so it can't be downloaded."),
    (("copyright",), "This video cannot be downloaded due to a copyright claim."),
    (("unsupported url", "no suitable extractor"), "There is no video at this link. Copy the link of one video."),
]


def clean_error_message(exc: Exception) -> str:
    """Turn a download or FFmpeg error into a sentence a person can act on.

    Only errors written for people are shown. Anything else can hold paths or settings, so it goes to the log.
    """
    text = re.sub(r"\x1b\[[0-9;]*m", "", str(exc))  # colours, when the server runs in a terminal
    lower = text.lower()
    for signs, message in KNOWN:
        if any(sign in lower for sign in signs):
            return message

    if not (isinstance(exc, YoutubeDLError) or type(exc) is RuntimeError):
        logger.error("Unexpected error", exc_info=exc)
        return GENERIC
    text = re.split(r"\s*(?:;? ?please report this issue|See\s+https://github\.com|\(caused by)", text)[0]
    text = re.sub(r"^ERROR:\s*(?:\[[^\]]+\]\s*(?:[\w\-]{1,25}:\s*)?)?", "", text)
    text = re.sub(r"://[^/\s@]+@", "://", text)  # a proxy's name and password
    text = re.sub(r"(?<![\w:/.])/(?:[^/\s'\"]+/)+", "", text).strip()  # folders on this computer
    return text if len(text) > 3 else GENERIC
