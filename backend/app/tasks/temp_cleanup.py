"""Deletes downloads from TEMP_DIR after a while.

It looks at the files themselves, so ones left behind by a restart or a failed download go too.
"""

import asyncio
import logging
import re
import time
from collections import defaultdict
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)

EVERY_SECONDS = 300
JOB_FILE = re.compile(r"([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})\..+")


def sweep() -> None:
    """Delete the files of jobs with no change for CLEANUP_DELAY_SECONDS. Leaves other files alone."""
    jobs: dict[str, list[Path]] = defaultdict(list)
    for path in settings.temp_path.glob("*"):
        if (match := JOB_FILE.fullmatch(path.name)) and path.is_file():
            jobs[match[1]].append(path)
    cutoff = time.time() - settings.CLEANUP_DELAY_SECONDS
    for files in jobs.values():
        try:
            if max(path.stat().st_mtime for path in files) < cutoff:
                for path in files:
                    path.unlink(missing_ok=True)
        except FileNotFoundError:
            pass  # a running download renamed one of its parts; look again next time


async def run() -> None:
    while True:
        try:
            await asyncio.to_thread(sweep)
        except OSError:
            logger.exception("Could not delete old downloads, will try again")
        await asyncio.sleep(EVERY_SECONDS)
