"""Signed links for private media, and responses that let players seek."""

import re
import time
from pathlib import Path
from urllib.parse import quote

import aiofiles
import jwt
from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse

from app.config import settings
from app.services import storage

DAY = 86400
CHUNK = 256 * 1024


def sign_media(relative_path: str, filename: str) -> str:
    """Token for one file. <audio> and <video> can't send a login header, so the link carries this.

    It stays the same all day, so refreshing the page data doesn't restart playback. It has no
    "sub" claim, so it can't be used to sign in.
    """
    expires = (int(time.time()) // DAY + 2) * DAY
    return jwt.encode(
        {"media": relative_path, "name": filename, "exp": expires}, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )


def read_media_token(token: str) -> tuple[str, str]:
    """What the link is for, and the name to download it under."""
    try:
        data = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return data["media"], data["name"]
    except (jwt.InvalidTokenError, KeyError) as exc:
        raise HTTPException(403, "This link has expired. Refresh the page.") from exc


def media_file(relative_path: str) -> Path:
    path = settings.media_path / relative_path
    if not path.is_file():
        raise HTTPException(404, "This file has been deleted. Import the song or make the remix again.")
    return path


async def bucket_response(key: str, filename: str | None = None, download: bool = True) -> Response:
    """Send the browser to the file in the bucket."""
    if not settings.r2_enabled:
        raise HTTPException(503, "The storage for saved files isn't set up here.")
    return RedirectResponse(await storage.link(key, filename, download), headers={"Cache-Control": "no-store"})


def media_response(request: Request, path: Path, filename: str, download: bool) -> Response:
    media_type = "audio/mpeg" if path.suffix == ".mp3" else "video/mp4"
    if download:
        return FileResponse(path, media_type=media_type, filename=filename)

    size = path.stat().st_size
    headers = {"Accept-Ranges": "bytes", "Content-Disposition": f"inline; filename*=UTF-8''{quote(filename)}"}
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", request.headers.get("range", ""))
    if not match or match.group(0) == "bytes=-":
        return FileResponse(path, media_type=media_type, headers=headers)

    first, last = match.groups()
    start = int(first) if first else max(0, size - int(last))
    end = min(int(last), size - 1) if first and last else size - 1
    if start > end or start >= size:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})

    async def body():
        async with aiofiles.open(path, "rb") as file:
            await file.seek(start)
            left = end - start + 1
            while left > 0 and (chunk := await file.read(min(CHUNK, left))):
                left -= len(chunk)
                yield chunk

    headers |= {"Content-Range": f"bytes {start}-{end}/{size}", "Content-Length": str(end - start + 1)}
    return StreamingResponse(body(), status_code=206, media_type=media_type, headers=headers)
