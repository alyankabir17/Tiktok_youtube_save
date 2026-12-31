import asyncio
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy import exists, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.middleware.rate_limiter import check_rate_limit
from app.models.remix import Remix, RemixTrack, Song
from app.models.remix_schemas import (
    ImportRequest,
    RemixInput,
    RemixResponse,
    ScanRequest,
    ScanResult,
    SongResponse,
)
from app.models.user import User
from app.services import song_import, storage
from app.services.remix_render import tempo_rate
from app.tasks import remix_worker
from app.utils.dependencies import get_current_user
from app.utils.errors import clean_error_message
from app.utils.media_response import media_file, media_response, read_media_token, sign_media

router = APIRouter(prefix="/api/remix", tags=["remix"])

BUSY = ("queued", "rendering")
FILE_TYPES = (".mp3", ".m4a", ".aac", ".wav", ".flac", ".ogg", ".opus", ".mp4", ".mov", ".mkv", ".webm")


async def remix_owner(user: User = Depends(get_current_user)) -> User:
    if user.email.lower() not in settings.remix_owners:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "The remix studio isn't turned on for this account.")
    return user


def _media_url(relative_path: str, name: str) -> str:
    return f"/api/remix/media/{sign_media(relative_path, name)}"


def _song_response(song: Song) -> SongResponse:
    result = SongResponse.model_validate(song)
    result.progress = remix_worker.progress.get(song.id)
    if song.status == "ready":
        result.media_url = _media_url(f"songs/{song.id}.mp4", f"{song.title}.mp4")
        result.expires_at = remix_worker.expires_at(remix_worker.song_path(song.id))
    return result


def _remix_response(remix: Remix) -> RemixResponse:
    result = RemixResponse.model_validate(remix)
    result.progress = remix_worker.progress.get(remix.id)
    if remix.match_tempo:
        target = next((t.song.bpm for t in remix.tracks if t.song.bpm), None)
        for shown, track in zip(result.tracks, remix.tracks, strict=True):
            shown.tempo_rate = round(tempo_rate(track.song.bpm, target), 4)
    if remix.output_file:
        extension = remix.output_file.rsplit(".", 1)[-1]
        result.media_format = extension
        stored = storage.in_bucket(remix.output_file)
        media = remix.output_file if stored else f"remixes/{remix.output_file}"
        result.media_url = _media_url(media, f"{remix.title}.{extension}")
        if not stored:
            result.expires_at = remix_worker.expires_at(remix_worker.remix_path(remix.output_file))
    return result


async def _get_song(db: AsyncSession, user: User, song_id: uuid.UUID) -> Song:
    song = await db.scalar(select(Song).where(Song.id == song_id, Song.user_id == user.id))
    if song is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Song not found")
    return song


async def _get_remix(db: AsyncSession, user: User, remix_id: uuid.UUID) -> Remix:
    remix = await db.scalar(
        select(Remix)
        .where(Remix.id == remix_id, Remix.user_id == user.id)
        .execution_options(populate_existing=True)
    )
    if remix is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Remix not found")
    return remix


async def _build_tracks(db: AsyncSession, user: User, payload: RemixInput) -> list[RemixTrack]:
    ids = {t.song_id for t in payload.tracks}
    songs = {
        s.id: s for s in await db.scalars(select(Song).where(Song.id.in_(ids), Song.user_id == user.id))
    }
    tracks: list[RemixTrack] = []
    fade_in = 0.0
    for position, item in enumerate(payload.tracks):
        song = songs.get(item.song_id)
        if song is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "One of these songs is no longer in your library.")
        # A song without its file can stay in a draft; it is imported again before rendering
        if not song.duration_seconds:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"“{song.title}” is still being imported.")
        if item.end_seconds > song.duration_seconds + 0.5:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"A section ends after “{song.title}” does.")

        last = position == len(payload.tracks) - 1
        fade_out = 0.0 if last else item.crossfade_seconds
        # Leaves room for tempo matching, which can shorten a section by about a tenth
        if fade_in + fade_out > 0.8 * (item.end_seconds - item.start_seconds):
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                f"The crossfades are too long for the “{song.title}” section. Shorten them or use more of the song.",
            )
        fade_in = fade_out
        values = item.model_dump() | {"end_seconds": min(item.end_seconds, song.duration_seconds)}
        tracks.append(RemixTrack(position=position, **values))
    return tracks


# --- Songs -----------------------------------------------------------------


@router.post("/scan", response_model=list[ScanResult], dependencies=[Depends(check_rate_limit)])
async def scan_source(payload: ScanRequest, user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)):
    """List the videos behind a channel, playlist or video link without importing them."""
    try:
        found = await song_import.scan(payload.source)
    except ValueError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, clean_error_message(exc)) from exc
    known = set(await db.scalars(select(Song.youtube_id).where(Song.user_id == user.id)))
    return [ScanResult(**song, in_library=song["youtube_id"] in known) for song in found]


@router.get("/songs", response_model=list[SongResponse])
async def list_songs(user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)):
    songs = await db.scalars(select(Song).where(Song.user_id == user.id).order_by(Song.created_at.desc(), Song.title))
    return [_song_response(song) for song in songs]


@router.post("/songs", response_model=list[SongResponse], status_code=status.HTTP_202_ACCEPTED)
async def import_songs(payload: ImportRequest, user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)):
    """Queue songs for import. Ones already in the library are skipped, unless they failed or expired."""
    rows = {s.youtube_id: {"id": uuid.uuid4(), "user_id": user.id, **s.model_dump()} for s in payload.songs}
    songs = (
        await db.scalars(
            insert(Song)
            .values(list(rows.values()))
            .on_conflict_do_update(
                constraint="uq_songs_user_youtube",
                set_={"status": "queued", "error": None},
                where=Song.status.in_(("failed", "expired")),
            )
            .returning(Song)
        )
    ).all()
    await db.commit()
    for song in songs:
        remix_worker.enqueue_song(song.id)
    return [_song_response(song) for song in songs]


async def _receive_file(request: Request, song_id: uuid.UUID) -> None:
    """Write the request body to this computer's media folder as it arrives. It goes nowhere else."""
    limit = settings.MAX_DOWNLOAD_SIZE_MB * 1024**2
    too_big = HTTPException(
        status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Files can be up to {settings.MAX_DOWNLOAD_SIZE_MB} MB."
    )
    size = int(request.headers.get("content-length") or 0)
    if size > limit:
        raise too_big
    target = remix_worker.upload_path(song_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(target.parent).free < song_import.MIN_FREE_BYTES + 2 * size:
        raise HTTPException(
            status.HTTP_507_INSUFFICIENT_STORAGE, "There isn't enough free disk space. Free some space and try again."
        )
    received = 0
    try:
        with target.open("wb") as file:
            async for chunk in request.stream():
                received += len(chunk)
                if received > limit:
                    raise too_big
                file.write(chunk)
        if not received:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "This file is empty.")
    except BaseException:  # also when the browser goes away half way
        target.unlink(missing_ok=True)
        raise


def _check_file_name(name: str) -> str:
    if Path(name).suffix.lower() not in FILE_TYPES:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "Choose an MP3, M4A, WAV, FLAC, OGG, MP4, MOV, MKV or WEBM file.",
        )
    return Path(name).stem.strip()[:500] or "Untitled"


@router.post("/songs/file", response_model=SongResponse, status_code=status.HTTP_202_ACCEPTED)
async def add_file(
    request: Request,
    name: str = Query(min_length=1, max_length=1000),
    user: User = Depends(remix_owner),
    db: AsyncSession = Depends(get_db),
):
    """Add a song from a file on this computer. The request body is the file itself."""
    title = _check_file_name(name)
    await db.commit()  # don't hold a database connection while the file is copied
    song = Song(id=uuid.uuid4(), user_id=user.id, title=title, status="queued")
    await _receive_file(request, song.id)
    db.add(song)
    try:
        await db.commit()
    except BaseException:
        remix_worker.upload_path(song.id).unlink(missing_ok=True)
        raise
    remix_worker.enqueue_song(song.id)
    return _song_response(await _get_song(db, user, song.id))


@router.put("/songs/{song_id}/file", response_model=SongResponse, status_code=status.HTTP_202_ACCEPTED)
async def replace_file(
    song_id: uuid.UUID,
    request: Request,
    name: str = Query(min_length=1, max_length=1000),
    user: User = Depends(remix_owner),
    db: AsyncSession = Depends(get_db),
):
    """Bring back the file of a song whose copy was deleted, or that could not be read."""
    _check_file_name(name)
    song = await _get_song(db, user, song_id)
    if song.youtube_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "This song comes from YouTube. Import it again instead.")
    if song.status not in ("failed", "expired") and not _is_missing(song):
        raise HTTPException(status.HTTP_409_CONFLICT, "This song doesn't need its file again.")
    await db.commit()
    await _receive_file(request, song_id)
    song.status, song.error = "queued", None
    await db.commit()
    remix_worker.enqueue_song(song_id)
    return _song_response(song)


def _is_missing(song: Song) -> bool:
    return song.status == "ready" and not remix_worker.song_path(song.id).exists()


@router.post("/songs/{song_id}/retry", response_model=SongResponse, status_code=status.HTTP_202_ACCEPTED)
async def retry_song(song_id: uuid.UUID, user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)):
    song = await _get_song(db, user, song_id)
    if not song.youtube_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "This song came from a file. Choose the file again.")
    if song.status not in ("failed", "expired") and not _is_missing(song):
        raise HTTPException(status.HTTP_409_CONFLICT, "This song doesn't need importing again.")
    song.status, song.error = "queued", None
    await db.commit()
    remix_worker.enqueue_song(song.id)
    return _song_response(song)


@router.delete("/songs/{song_id}")
async def delete_song(song_id: uuid.UUID, user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)):
    song = await _get_song(db, user, song_id)
    if song.status in ("downloading", "analyzing"):
        raise HTTPException(status.HTTP_409_CONFLICT, "Wait until this song has finished importing.")
    if await db.scalar(select(exists().where(RemixTrack.song_id == song.id))):
        raise HTTPException(status.HTTP_409_CONFLICT, "This song is used in a remix. Remove it from the remix first.")
    await db.delete(song)
    await db.commit()
    remix_worker.song_path(song_id).unlink(missing_ok=True)
    remix_worker.upload_path(song_id).unlink(missing_ok=True)
    return {"success": True}


# --- Remixes ---------------------------------------------------------------


@router.get("/remixes", response_model=list[RemixResponse])
async def list_remixes(user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)):
    remixes = await db.scalars(select(Remix).where(Remix.user_id == user.id).order_by(Remix.updated_at.desc()))
    return [_remix_response(remix) for remix in remixes]


@router.post("/remixes", response_model=RemixResponse, status_code=status.HTTP_201_CREATED)
async def create_remix(payload: RemixInput, user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)):
    remix = Remix(
        user_id=user.id,
        title=payload.title,
        output_format=payload.output_format,
        match_tempo=payload.match_tempo,
        tracks=await _build_tracks(db, user, payload),
    )
    db.add(remix)
    await db.commit()
    return _remix_response(await _get_remix(db, user, remix.id))


@router.get("/remixes/{remix_id}", response_model=RemixResponse)
async def get_remix(remix_id: uuid.UUID, user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)):
    return _remix_response(await _get_remix(db, user, remix_id))


def _sound(remix: Remix) -> tuple:
    """Everything that changes the rendered file. The title doesn't."""
    return (
        remix.output_format,
        remix.match_tempo,
        [(t.song_id, t.start_seconds, t.end_seconds, t.crossfade_seconds, t.gain_db) for t in remix.tracks],
    )


@router.put("/remixes/{remix_id}", response_model=RemixResponse)
async def update_remix(
    remix_id: uuid.UUID, payload: RemixInput, user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)
):
    remix = await _get_remix(db, user, remix_id)
    if remix.status in BUSY:
        raise HTTPException(status.HTTP_409_CONFLICT, "This remix is being made. Cancel it before editing.")
    before = _sound(remix)
    tracks = await _build_tracks(db, user, payload)
    remix.tracks.clear()
    await db.flush()  # delete the old rows first, because positions are unique
    remix.tracks.extend(tracks)
    remix.title, remix.output_format, remix.match_tempo = payload.title, payload.output_format, payload.match_tempo
    if _sound(remix) != before:
        remix.needs_render = True
    await db.commit()
    return _remix_response(await _get_remix(db, user, remix_id))


@router.post("/remixes/{remix_id}/render", response_model=RemixResponse, status_code=status.HTTP_202_ACCEPTED)
async def render_remix(remix_id: uuid.UUID, user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)):
    remix = await _get_remix(db, user, remix_id)
    if len(remix.tracks) < 2:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Add at least two sections to make a remix.")
    gone = {t.song.title for t in remix.tracks if t.song.status != "ready"}
    if gone:
        names = ", ".join(f"“{title}”" for title in sorted(gone))
        raise HTTPException(status.HTTP_409_CONFLICT, f"Import {names} again first. The files are deleted after a while.")
    # Conditional update, so a double click can't queue it twice
    changed = await db.execute(
        update(Remix).where(Remix.id == remix_id, Remix.status.not_in(BUSY)).values(status="queued", error=None)
    )
    await db.commit()
    if changed.rowcount:
        remix_worker.enqueue_remix(remix_id)
    return _remix_response(await _get_remix(db, user, remix_id))


@router.post("/remixes/{remix_id}/cancel", response_model=RemixResponse)
async def cancel_remix(remix_id: uuid.UUID, user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)):
    remix = await _get_remix(db, user, remix_id)
    settled = "ready" if remix.output_file else "draft"
    remix_worker.cancel_render(remix_id)  # stop the work first, so it can't change the status afterwards
    await db.execute(update(Remix).where(Remix.id == remix_id, Remix.status.in_(BUSY)).values(status=settled))
    await db.commit()
    return _remix_response(await _get_remix(db, user, remix_id))


@router.delete("/remixes/{remix_id}")
async def delete_remix(remix_id: uuid.UUID, user: User = Depends(remix_owner), db: AsyncSession = Depends(get_db)):
    remix = await _get_remix(db, user, remix_id)
    if remix.status in BUSY:
        raise HTTPException(status.HTTP_409_CONFLICT, "This remix is being made. Cancel it before deleting.")
    output = remix.output_file
    await db.delete(remix)
    await db.commit()
    if output:
        await remix_worker.delete_output(output)
    return {"success": True}


# --- Files -----------------------------------------------------------------


@router.get("/media/{token}")
async def get_media(token: str, request: Request, download: bool = False):
    media, name = read_media_token(token)
    if not storage.in_bucket(media):
        return media_response(request, media_file(media), name, download)
    if not settings.r2_enabled:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The storage for finished remixes isn't set up here.")
    link = await asyncio.to_thread(storage.link, media, name, download)
    return RedirectResponse(link, headers={"Cache-Control": "no-store"})
