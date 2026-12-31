"""Keeps finished remixes and signed-in people's downloads in a private Cloudflare R2 bucket.

Only used when the R2_ settings are filled in. Files are deleted for good after R2_KEEP_DAYS
(tasks/bucket_cleanup.py). When something doesn't work here, the file on this machine is used as if
there were no bucket.
"""

import asyncio
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from app.config import settings

logger = logging.getLogger(__name__)

REMIXES = "remixes/"
DOWNLOADS = "downloads/"
LINK_SECONDS = 6 * 3600
TYPES = {
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".mov": "video/quicktime",
}

# One upload at a time: it saves memory, and two files can't both take the last free space
_uploads = ThreadPoolExecutor(max_workers=1, thread_name_prefix="r2-upload")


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


def _disposition(kind: str, filename: str) -> str:
    return f"{kind}; filename*=UTF-8''{quote(filename, safe='')}"


def _files(prefix: str = "") -> list[dict]:
    pages = _client().get_paginator("list_objects_v2").paginate(Bucket=settings.R2_BUCKET, Prefix=prefix)
    return [item for page in pages for item in page.get("Contents", [])]


def _upload(path: Path, key: str, filename: str, cancelled: threading.Event) -> bool:
    used = sum(item["Size"] for item in _files())  # everything, including files this app didn't put there
    if used + path.stat().st_size > settings.R2_MAX_GB * 1e9:
        logger.warning("The bucket has reached R2_MAX_GB, so %s was not added", key)
        return False
    from boto3.s3.transfer import TransferConfig

    def check(_bytes: int) -> None:
        if cancelled.is_set():
            raise _Cancelled

    _client().upload_file(
        str(path),
        settings.R2_BUCKET,
        key,
        ExtraArgs={
            "ContentType": TYPES.get(path.suffix, "application/octet-stream"),
            "ContentDisposition": _disposition("attachment", filename),
        },
        Callback=check,
        Config=TransferConfig(max_concurrency=2),  # gentle on a small server and a weak connection
    )
    if cancelled.is_set():  # too late to stop it, so take it out again
        _client().delete_object(Bucket=settings.R2_BUCKET, Key=key)
        return False
    return True


async def store(path: Path, key: str, filename: str) -> bool:
    """Copy a finished file to the bucket. False means it isn't there."""
    if not settings.r2_enabled:
        return False
    cancelled = threading.Event()
    try:
        return await asyncio.get_running_loop().run_in_executor(_uploads, _upload, path, key, filename, cancelled)
    except asyncio.CancelledError:
        cancelled.set()
        raise
    except Exception as exc:
        logger.warning("Could not store %s in the bucket: %s", key, type(exc).__name__)
        return False


async def delete(key: str) -> bool:
    try:
        await asyncio.to_thread(lambda: _client().delete_object(Bucket=settings.R2_BUCKET, Key=key))
        return True
    except Exception as exc:
        logger.warning("Could not delete %s from the bucket: %s", key, type(exc).__name__)
        return False


async def older_than(prefix: str, cutoff: datetime) -> list[str]:
    files = await asyncio.to_thread(_files, prefix)
    return [item["Key"] for item in files if item["LastModified"] < cutoff]


async def link(key: str, filename: str | None = None, download: bool = True) -> str:
    """A temporary address for the browser. Made here, without asking R2."""
    params = {"Bucket": settings.R2_BUCKET, "Key": key}
    if filename:  # otherwise the name it was stored under
        params["ResponseContentDisposition"] = _disposition("attachment" if download else "inline", filename)
    return await asyncio.to_thread(
        lambda: _client().generate_presigned_url("get_object", Params=params, ExpiresIn=LINK_SECONDS)
    )
