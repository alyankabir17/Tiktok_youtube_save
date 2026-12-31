"""Imports songs and renders remixes in the background, one of each at a time.

State lives in the database, so work that was interrupted by a restart is picked up again.
Only live percentages are kept in memory. Media files are temporary: they are deleted
MEDIA_KEEP_HOURS after a song was imported or last used, or a remix was made. With an R2 bucket,
finished remixes go there instead, and are deleted after R2_KEEP_DAYS.
"""

import asyncio
import logging
import os
import re
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import case, select, update

from app.config import settings
from app.database import AsyncSessionLocal
from app.models.remix import Remix, RemixTrack, Song
from app.services import media_tools, remix_render, song_import, storage
from app.utils.errors import clean_error_message

logger = logging.getLogger(__name__)

CLEANUP_EVERY_SECONDS = 600
RESUME_EVERY_SECONDS = 30
IN_BUCKET = "r2:"  # start of Remix.output_file for a file that is in the bucket

progress: dict[uuid.UUID, int] = {}
_songs: asyncio.Queue[uuid.UUID] = asyncio.Queue()
_remixes: asyncio.Queue[uuid.UUID] = asyncio.Queue()
_loops: list[asyncio.Task[None]] = []
_rendering: dict[uuid.UUID, asyncio.Task[None]] = {}


def song_path(song_id: uuid.UUID):
    return settings.media_path / "songs" / f"{song_id}.mp4"


def upload_path(song_id: uuid.UUID):
    """The file as it was added, until it has been turned into song_path."""
    return settings.media_path / "songs" / f"{song_id}.upload"


def remix_path(filename: str):
    return settings.media_path / "remixes" / filename


def expires_at(path: Path) -> datetime | None:
    """When this file will be deleted, or None if it is gone or kept forever."""
    if settings.MEDIA_KEEP_HOURS <= 0 or not path.is_file():
        return None
    return datetime.fromtimestamp(path.stat().st_mtime + settings.MEDIA_KEEP_HOURS * 3600, UTC)


def bucket_key(output_file: str) -> str:
    return storage.REMIXES + output_file.removeprefix(IN_BUCKET)


def output_expires_at(output_file: str) -> datetime | None:
    if not output_file.startswith(IN_BUCKET):
        return expires_at(remix_path(output_file))
    if settings.R2_KEEP_DAYS <= 0:
        return None
    made = int(output_file.rsplit("-", 1)[1].split(".")[0])  # the name ends in the time it was made
    return datetime.fromtimestamp(made, UTC) + timedelta(days=settings.R2_KEEP_DAYS)


async def delete_output(name: str) -> None:
    """Delete a finished remix, wherever it is kept."""
    if name.startswith(IN_BUCKET):
        await storage.delete(bucket_key(name))
    else:
        remix_path(name).unlink(missing_ok=True)


def enqueue_song(song_id: uuid.UUID) -> None:
    _songs.put_nowait(song_id)


def enqueue_remix(remix_id: uuid.UUID) -> None:
    _remixes.put_nowait(remix_id)


def cancel_render(remix_id: uuid.UUID) -> None:
    if task := _rendering.get(remix_id):
        task.cancel()


async def _set(model, item_id: uuid.UUID, **values) -> None:
    async with AsyncSessionLocal() as db:
        await db.execute(update(model).where(model.id == item_id).values(**values))
        await db.commit()


async def _import_song(song_id: uuid.UUID) -> None:
    async with AsyncSessionLocal() as db:
        song = await db.get(Song, song_id)
    if song is None or song.status != "queued":
        return

    target = song_path(song_id)
    try:
        info = {}
        if song.youtube_id:
            await _set(Song, song_id, status="downloading", error=None)
            info = await song_import.download_song(
                song.youtube_id, target, lambda percent: progress.__setitem__(song_id, percent)
            )
            await _set(Song, song_id, status="analyzing")
        else:
            await _set(Song, song_id, status="analyzing", error=None)
            await media_tools.prepare_file(upload_path(song_id), target, song_import.MAX_SONG_SECONDS)
        media = await media_tools.probe(target)
        if not song.youtube_id and song.duration_seconds and abs(media.duration - song.duration_seconds) > 1:
            raise RuntimeError("This is a different file: its length doesn't match. Choose the same file as before.")
        analysis = await media_tools.analyze(target)
        await _set(
            Song,
            song_id,
            status="ready",
            title=(info.get("title") or song.title)[:500],
            channel=(info.get("channel") or info.get("uploader") or song.channel or "")[:255] or None,
            duration_seconds=media.duration,
            file_size=target.stat().st_size,
            bpm=analysis.bpm,
            loudness_lufs=analysis.loudness_lufs,
            waveform=analysis.waveform,
        )
    except Exception as exc:
        logger.exception("Import of song %s failed", song_id)
        target.unlink(missing_ok=True)
        await _set(Song, song_id, status="failed", error=clean_error_message(exc)[:500])
    finally:
        upload_path(song_id).unlink(missing_ok=True)
        progress.pop(song_id, None)


async def _render_remix(remix_id: uuid.UUID) -> None:
    async with AsyncSessionLocal() as db:
        remix = await db.get(Remix, remix_id)
    if remix is None or remix.status != "queued":
        return

    # If this is cancelled, the cancel route has already set the status. If the server stops
    # instead, "rendering" stays in the database and the render restarts next time.
    try:
        await _set(Remix, remix_id, status="rendering", error=None)
        sections = []
        for track in remix.tracks:
            path = song_path(track.song_id)
            if not path.exists():
                raise RuntimeError(f"The file for “{track.song.title}” is missing. Import the song again.")
            os.utime(path)  # still in use, so keep it for longer
            sections.append(
                remix_render.Section(
                    path=path,
                    has_video=(await media_tools.probe(path)).has_video,
                    start=track.start_seconds,
                    end=track.end_seconds,
                    crossfade=track.crossfade_seconds,
                    gain_db=track.gain_db,
                    bpm=track.song.bpm,
                    loudness_lufs=track.song.loudness_lufs,
                )
            )
        if remix.match_tempo:
            remix_render.apply_tempo_match(sections)

        # A new name per render, so a browser never plays an older cached version
        output = remix_path(f"{remix_id}-{int(time.time())}.{remix.output_format}")
        output.parent.mkdir(parents=True, exist_ok=True)
        await remix_render.render(
            sections, output, remix.output_format == "mp4", lambda percent: progress.__setitem__(remix_id, percent)
        )
        media = await media_tools.probe(output)
        size = output.stat().st_size
        stored = await storage.store(output, storage.REMIXES + output.name, f"{remix.title}{output.suffix}")
        kept_as = IN_BUCKET + output.name if stored else output.name
        await _set(
            Remix,
            remix_id,
            status="ready",
            output_file=kept_as,
            output_size=size,
            output_duration=media.duration,
            needs_render=False,
        )
        if stored:
            output.unlink(missing_ok=True)
        if remix.output_file and remix.output_file != kept_as:
            await delete_output(remix.output_file)
    except Exception as exc:
        logger.exception("Render of remix %s failed", remix_id)
        await _set(Remix, remix_id, status="failed", error=clean_error_message(exc)[:500])
    finally:
        progress.pop(remix_id, None)


async def forget_output(db, output_file: str) -> None:
    """The finished file is about to be deleted, so its remix has to be made again."""
    await db.execute(
        update(Remix)
        .where(Remix.output_file == output_file)
        .values(
            status=case((Remix.status == "ready", "draft"), else_=Remix.status),
            output_file=None,
            output_size=None,
            output_duration=None,
            needs_render=True,
        )
    )
    await db.commit()


def _old_files(folder: str, name_pattern: str) -> list[Path]:
    """Files past their time. Only names this app creates, in case MEDIA_DIR holds anything else."""
    cutoff = time.time() - settings.MEDIA_KEEP_HOURS * 3600
    return [
        path
        for path in (settings.media_path / folder).glob("*")
        if path.is_file() and re.fullmatch(name_pattern, path.name) and path.stat().st_mtime < cutoff
    ]


async def expire_files() -> None:
    if settings.MEDIA_KEEP_HOURS <= 0:
        return
    unique_id = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
    async with AsyncSessionLocal() as db:
        in_use = set(
            await db.scalars(
                select(RemixTrack.song_id).join(Remix).where(Remix.status.in_(("queued", "rendering")))
            )
        )
        in_use |= set(await db.scalars(select(Song.id).where(Song.status.in_(("downloading", "analyzing")))))
        for path in _old_files("songs", unique_id + r"\..+"):
            song_id = uuid.UUID(path.name[:36])
            if song_id in in_use:
                continue
            await db.execute(update(Song).where(Song.id == song_id, Song.status == "ready").values(status="expired"))
            await db.commit()
            path.unlink(missing_ok=True)
        for path in _old_files("remixes", unique_id + r"-\d+\..+"):
            await forget_output(db, path.name)
            path.unlink(missing_ok=True)


async def _cleanup_loop() -> None:
    while True:
        try:
            await expire_files()
        except Exception as exc:
            logger.warning("Could not delete old media files, will try again: %s", exc)
        await asyncio.sleep(CLEANUP_EVERY_SECONDS)


async def _song_loop() -> None:
    while True:
        song_id = await _songs.get()
        try:
            await _import_song(song_id)
        except Exception:
            logger.exception("Could not update song %s", song_id)


async def _remix_loop() -> None:
    while True:
        remix_id = await _remixes.get()
        task = _rendering[remix_id] = asyncio.create_task(_render_remix(remix_id))
        try:
            await asyncio.wait({task})
            if not task.cancelled() and task.exception():
                logger.error("Could not update remix %s", remix_id, exc_info=task.exception())
        except asyncio.CancelledError:
            task.cancel()
            await asyncio.wait({task})
            raise
        finally:
            _rendering.pop(remix_id, None)


async def _resume_unfinished() -> None:
    async with AsyncSessionLocal() as db:
        for model, states, enqueue in (
            (Song, ("queued", "downloading", "analyzing"), enqueue_song),
            (Remix, ("queued", "rendering"), enqueue_remix),
        ):
            ids = (await db.scalars(select(model.id).where(model.status.in_(states)))).all()
            if ids:
                await db.execute(update(model).where(model.id.in_(ids)).values(status="queued"))
                await db.commit()
                for item_id in ids:
                    enqueue(item_id)


async def _resume_when_possible() -> None:
    """The database may only become reachable later, for example once a VPN is on."""
    while True:
        try:
            return await _resume_unfinished()
        except Exception as exc:
            logger.warning("Could not look for unfinished remix work, will try again: %s", exc)
        await asyncio.sleep(RESUME_EVERY_SECONDS)


async def start() -> None:
    global _songs, _remixes
    # A queue belongs to the event loop that first waits on it, so each start needs new ones
    _songs, _remixes = asyncio.Queue(), asyncio.Queue()
    if not settings.remix_owners:
        return
    loops = (_resume_when_possible, _song_loop, _remix_loop, _cleanup_loop)
    _loops.extend(asyncio.create_task(loop()) for loop in loops)


async def stop() -> None:
    for task in _loops:
        task.cancel()
    await asyncio.gather(*_loops, return_exceptions=True)
    _loops.clear()
