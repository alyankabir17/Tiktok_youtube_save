"""Keeps finished remixes in a private Cloudflare R2 bucket, when the R2_ settings are filled in.

The database holds only the name, "r2:<file>". Anything that doesn't work here leaves the file on this
machine, where it is deleted after MEDIA_KEEP_HOURS as it is without a bucket.
"""

import asyncio
import logging
import threading
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from app.config import settings

logger = logging.getLogger(__name__)

MARK = "r2:"
FOLDER = "remixes/"
LINK_SECONDS = 6 * 3600


class _Cancelled(Exception):
    pass


@lru_cache
def _client():
    import boto3  # only loaded when it is used, because it takes a lot of memory
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=settings.R2_ENDPOINT_URL,
        aws_access_key_id=settings.R2_ACCESS_KEY_ID,
        aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
        region_name="auto",
        config=Config(
            signature_version="s3v4",
            connect_timeout=10,
            read_timeout=60,
            retries={"max_attempts": 3},
            request_checksum_calculation="when_required",
            response_checksum_validation="when_required",
        ),
    )


def in_bucket(name: str) -> bool:
    return name.startswith(MARK)


def _key(name: str) -> str:
    return FOLDER + name.removeprefix(MARK)


def _used_bytes() -> int:
    """Everything in the bucket, including files this app didn't put there."""
    pages = _client().get_paginator("list_objects_v2").paginate(Bucket=settings.R2_BUCKET)
    return sum(item["Size"] for page in pages for item in page.get("Contents", []))


def _upload(path: Path, cancelled: threading.Event) -> bool:
    if _used_bytes() + path.stat().st_size > settings.R2_MAX_GB * 1e9:
        logger.warning("The bucket has reached R2_MAX_GB, so %s stays on this machine", path.name)
        return False

    from boto3.s3.transfer import TransferConfig

    def check(_bytes: int) -> None:
        if cancelled.is_set():
            raise _Cancelled

    _client().upload_file(
        str(path),
        settings.R2_BUCKET,
        _key(path.name),
        ExtraArgs={"ContentType": "audio/mpeg" if path.suffix == ".mp3" else "video/mp4"},
        Callback=check,
        Config=TransferConfig(max_concurrency=2),  # gentle on a small server and a weak connection
    )
    if cancelled.is_set():  # too late to stop it, so take it out again
        _client().delete_object(Bucket=settings.R2_BUCKET, Key=_key(path.name))
        return False
    return True


async def store(path: Path) -> str:
    """Copy a finished file to the bucket. Returns the name to remember: the bucket's, or the local one."""
    if not settings.r2_enabled:
        return path.name
    cancelled = threading.Event()
    try:
        if await asyncio.to_thread(_upload, path, cancelled):
            return MARK + path.name
    except asyncio.CancelledError:
        cancelled.set()
        raise
    except Exception as exc:
        logger.warning("Could not store %s in the bucket, so it stays on this machine: %s", path.name, type(exc).__name__)
    return path.name


async def delete(name: str) -> None:
    try:
        await asyncio.to_thread(lambda: _client().delete_object(Bucket=settings.R2_BUCKET, Key=_key(name)))
    except Exception as exc:
        logger.warning("Could not delete %s from the bucket: %s", name, type(exc).__name__)


def link(name: str, filename: str, download: bool) -> str:
    """A temporary address the browser can play or download the file from. Made here, without asking R2."""
    kind = "attachment" if download else "inline"
    return _client().generate_presigned_url(
        "get_object",
        Params={
            "Bucket": settings.R2_BUCKET,
            "Key": _key(name),
            "ResponseContentDisposition": f"{kind}; filename*=UTF-8''{quote(filename, safe='')}",
        },
        ExpiresIn=LINK_SECONDS,
    )
