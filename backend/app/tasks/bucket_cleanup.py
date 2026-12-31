"""Deletes files from the R2 bucket for good, R2_KEEP_DAYS after they were stored."""

import asyncio
import logging
import re
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from app.config import settings
from app.database import AsyncSessionLocal
from app.models.download_history import DownloadHistory
from app.services import storage
from app.tasks import remix_worker

logger = logging.getLogger(__name__)

EVERY_SECONDS = 3600
UNIQUE_ID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"


async def sweep() -> None:
    """Only touches names this app creates, in case the bucket holds anything else."""
    if not settings.r2_enabled or settings.R2_KEEP_DAYS <= 0:
        return
    cutoff = datetime.now(UTC) - timedelta(days=settings.R2_KEEP_DAYS)
    for key in await storage.older_than(storage.REMIXES, cutoff):
        name = key.removeprefix(storage.REMIXES)
        if re.fullmatch(UNIQUE_ID + r"-\d+\.\w+", name):
            async with AsyncSessionLocal() as db:
                await remix_worker.forget_output(db, remix_worker.IN_BUCKET + name)
            await storage.delete(key)
    for key in await storage.older_than(storage.DOWNLOADS, cutoff):
        name = key.removeprefix(storage.DOWNLOADS)
        if re.fullmatch(UNIQUE_ID, name):
            async with AsyncSessionLocal() as db:
                await db.execute(
                    update(DownloadHistory).where(DownloadHistory.id == uuid.UUID(name)).values(status="completed")
                )
                await db.commit()
            await storage.delete(key)


async def run() -> None:
    while True:
        try:
            await sweep()
        except Exception as exc:
            logger.warning("Could not delete old files from the bucket, will try again: %s", type(exc).__name__)
        await asyncio.sleep(EVERY_SECONDS)
