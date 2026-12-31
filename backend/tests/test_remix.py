import asyncio
import os
import re
import shutil
import subprocess
import time
import uuid
from datetime import UTC, datetime

import asyncpg
import numpy as np
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from alembic import command
from app.config import settings
from app.database import engine
from app.main import app
from app.routers import download
from app.services import media_tools, remix_render, song_import
from app.services.remix_render import Section
from app.tasks import bucket_cleanup, remix_worker
from app.utils.errors import clean_error_message
from app.utils.media_response import sign_media

from .conftest import TEST_DB

RATE = 11025


def click_track(bpm: float, seconds: int = 40) -> np.ndarray:
    rng = np.random.default_rng(1)
    samples = rng.normal(0, 0.005, RATE * seconds).astype(np.float32)
    burst = (np.sin(np.arange(600) * 0.4) * np.exp(-np.arange(600) / 120)).astype(np.float32)
    for beat in np.arange(0, seconds - 0.2, 60 / bpm):
        at = int(beat * RATE)
        samples[at : at + 600] += burst
    return samples


@pytest.mark.parametrize("bpm", [72, 90, 104, 120, 128, 140])
def test_bpm_of_a_steady_beat(bpm):
    found = media_tools.estimate_bpm(click_track(bpm))
    assert any(abs(found - bpm * k) < 1 for k in (0.5, 1, 2)), found


def test_no_bpm_for_noise_or_silence():
    noise = np.random.default_rng(2).normal(0, 0.3, RATE * 30).astype(np.float32)
    assert media_tools.estimate_bpm(noise) is None
    assert media_tools.estimate_bpm(np.zeros(RATE * 30, dtype=np.float32)) is None


def test_tempo_rate():
    assert remix_render.tempo_rate(100, 105) == pytest.approx(1.05)
    assert remix_render.tempo_rate(60, 122) == pytest.approx(122 / 120)  # double time
    assert remix_render.tempo_rate(100, 130) == 1  # too far apart
    assert remix_render.tempo_rate(None, 120) == 1


@pytest.mark.parametrize(
    "given,expected",
    [
        ("@my.channel", "https://www.youtube.com/@my.channel/videos"),
        ("youtube.com/@me/featured", "https://www.youtube.com/@me/videos"),
        ("https://www.youtube.com/channel/UC123/", "https://www.youtube.com/channel/UC123/videos"),
        ("https://www.youtube.com/watch?v=abcdefghijk&list=RDx", "https://www.youtube.com/watch?v=abcdefghijk"),
        ("https://www.youtube.com/playlist?list=PL1", "https://www.youtube.com/playlist?list=PL1"),
    ],
)
def test_normalize_source(given, expected):
    assert song_import.normalize_source(given) == expected


@pytest.mark.parametrize("bad", ["https://evil.com/youtube.com", "http://127.0.0.1:8000", "file:///etc/passwd", "hello"])
def test_normalize_source_rejects_other_sites(bad):
    with pytest.raises(ValueError):
        song_import.normalize_source(bad)


def test_bot_check_is_explained():
    message = clean_error_message(Exception("ERROR: [youtube] abc: Sign in to confirm you’re not a bot. Use --cookies"))
    assert message.startswith("YouTube is blocking downloads")


# --- Through the API, with real FFmpeg work and a stand-in for YouTube -------------


def make_song(path, freq, seconds, color, size="640x360"):
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color={color}:s={size}:r=25:d={seconds}",
         "-f", "lavfi", "-i", f"sine={freq}:d={seconds}", "-c:v", "libx264", "-preset", "ultrafast",
         "-c:a", "aac", "-shortest", str(path)],
        check=True,
    )  # fmt: skip


@pytest.fixture(scope="module")
def sources(tmp_path_factory):
    folder = tmp_path_factory.mktemp("sources")
    make_song(folder / "aaaaaaaaaaa.mp4", 300, 20, "red")
    make_song(folder / "bbbbbbbbbbb.mp4", 900, 15, "blue", "360x640")  # portrait
    return folder


async def empty_test_database():
    url = make_url(TEST_DB).set(drivername="postgresql")
    # This deletes every table, so it only ever runs on a test database on this computer
    if url.host not in ("127.0.0.1", "localhost") or not (url.database or "").startswith("remix_test"):
        pytest.exit("TEST_DATABASE_URL must be a local database whose name starts with remix_test", returncode=2)
    connection = await asyncpg.connect(url.render_as_string(hide_password=False))
    await connection.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    await connection.close()


@pytest.fixture(scope="module")
def client(sources):
    asyncio.run(empty_test_database())
    command.upgrade(Config("alembic.ini"), "head")

    async def fake_download(youtube_id, target, on_progress):
        source = sources / f"{youtube_id}.mp4"
        if not source.exists():
            raise RuntimeError("ERROR: [youtube] zzzzzzzzzzz: Video unavailable")
        target.parent.mkdir(parents=True, exist_ok=True)
        on_progress(50)
        shutil.copy(source, target)
        return {"title": f"Song {youtube_id[0]}", "channel": "Me"}

    song_import.download_song = fake_download
    with TestClient(app, client=("127.0.0.1", 50000)) as c:  # the history stores a real address
        yield c


def sign_up(client, email):
    r = client.post("/api/auth/register", json={"email": email, "password": "secret123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['accessToken']}"}


@pytest.fixture(scope="module")
def owner(client):
    return sign_up(client, "owner@example.com")


def wait(client, headers, url, busy, seconds=90):
    deadline = time.time() + seconds
    while time.time() < deadline:
        data = client.get(url, headers=headers).json()
        items = data if isinstance(data, list) else [data]
        if not any(i["status"] in busy for i in items):
            return data
        time.sleep(0.2)
    raise AssertionError(f"Still busy: {data}")


IMPORTING = ("queued", "downloading", "analyzing")
RENDERING = ("queued", "rendering")


@pytest.fixture(scope="module")
def songs(client, owner):
    body = {"songs": [{"youtubeId": i * 11, "title": i} for i in "abz"]}
    r = client.post("/api/remix/songs", json=body, headers=owner)
    assert r.status_code == 202, r.text
    assert len(r.json()) == 3
    again = {"songs": body["songs"][:1]}
    assert client.post("/api/remix/songs", json=again, headers=owner).json() == []  # already there
    library = wait(client, owner, "/api/remix/songs", IMPORTING)
    return {s["youtubeId"][0]: s for s in library if s["youtubeId"]}


def section(song, start, end, fade=0.0):
    return {"songId": song["id"], "startSeconds": start, "endSeconds": end, "crossfadeSeconds": fade}


def test_only_the_owner_gets_in(client, owner):
    assert client.get("/api/remix/songs").status_code == 401
    other = sign_up(client, "other@example.com")
    assert client.get("/api/auth/me", headers=other).json()["user"]["remixEnabled"] is False
    assert client.get("/api/auth/me", headers=owner).json()["user"]["remixEnabled"] is True
    r = client.get("/api/remix/songs", headers=other)
    assert r.status_code == 403 and "isn't turned on" in r.json()["message"]


def test_import(songs):
    a = songs["a"]
    assert a["status"] == "ready" and a["title"] == "Song a"
    assert a["durationSeconds"] == pytest.approx(20, abs=0.2)
    assert len(a["waveform"]) == 800 and a["loudnessLufs"] < 0
    assert songs["z"]["status"] == "failed" and songs["z"]["error"] == "The video is unavailable or has been removed."


def test_media_link_seeks_and_is_not_a_login(client, songs):
    url = songs["a"]["mediaUrl"]
    full = client.get(url)
    assert full.status_code == 200
    part = client.get(url, headers={"Range": "bytes=100-199"})
    assert part.status_code == 206 and part.content == full.content[100:200]
    assert client.get(url, headers={"Range": "bytes=-50"}).content == full.content[-50:]
    assert client.get(url, headers={"Range": f"bytes={len(full.content)}-"}).status_code == 416
    token = url.rsplit("/", 1)[-1]
    assert client.get("/api/remix/songs", headers={"Authorization": f"Bearer {token}"}).status_code == 401
    assert client.get("/api/remix/media/nonsense").status_code == 403


def test_bad_sections_are_refused(client, owner, songs):
    def save(*tracks):
        return client.post("/api/remix/remixes", json={"title": "x", "tracks": list(tracks)}, headers=owner)

    assert save(section(songs["a"], 5, 5.5)).status_code == 422
    assert "ends after" in save(section(songs["a"], 0, 99)).json()["message"]
    assert "still being imported" in save(section(songs["z"], 0, 5)).json()["message"]
    assert "crossfades are too long" in save(section(songs["a"], 0, 5, 5), section(songs["b"], 0, 9)).json()["message"]
    assert save(section({"id": str(uuid.uuid4())}, 0, 5)).status_code == 400


@pytest.mark.parametrize("fmt", ["mp4", "mp3"])
def test_render(client, owner, songs, fmt, tmp_path):
    tracks = [section(songs["a"], 2, 10, 2), section(songs["b"], 0, 6), section(songs["a"], 12, 18)]
    r = client.post("/api/remix/remixes", json={"title": "Mix / 1", "outputFormat": fmt, "tracks": tracks}, headers=owner)
    assert r.status_code == 201, r.text
    url = f"/api/remix/remixes/{r.json()['id']}"
    assert client.post(f"{url}/render", headers=owner).status_code == 202
    done = wait(client, owner, url, RENDERING)
    assert done["status"] == "ready", done
    assert not done["needsRender"]
    assert done["outputDuration"] == pytest.approx(8 + 6 + 6 - 2, abs=0.15)

    download = client.get(done["mediaUrl"] + "?download=true")
    assert "Mix" in download.headers["content-disposition"]
    file = tmp_path / f"out.{fmt}"
    file.write_bytes(download.content)

    def loudness_at(freq, at):
        log = subprocess.run(
            ["ffmpeg", "-hide_banner", "-ss", str(at), "-t", "0.5", "-i", str(file), "-vn", "-af",
             f"bandpass=f={freq}:w=50,volumedetect", "-f", "null", "-"], capture_output=True, text=True,
        ).stderr  # fmt: skip
        return float(re.search(r"mean_volume: (-?[\d.]+)", log)[1])

    assert loudness_at(300, 3) > loudness_at(900, 3) + 15  # song a alone
    assert loudness_at(900, 9) > loudness_at(300, 9) + 15  # song b alone
    assert abs(loudness_at(300, 6.75) - loudness_at(900, 6.75)) < 6  # both, mid-crossfade
    assert loudness_at(300, 15) > loudness_at(900, 15) + 15  # back to song a

    if fmt == "mp4":
        def pixel(at):
            raw = subprocess.run(
                ["ffmpeg", "-v", "error", "-ss", str(at), "-i", str(file), "-frames:v", "1", "-vf",
                 "crop=2:2:960:540,scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True,
            ).stdout  # fmt: skip
            return raw[0], raw[2]

        for at, red in [(3, True), (10, False), (15, True)]:
            r_, b_ = pixel(at)
            assert (r_ > b_) is red, (at, r_, b_)

    # A new title doesn't need a new render; a new cut does
    body = {"title": "Renamed", "outputFormat": fmt, "tracks": tracks}
    assert client.put(url, json=body, headers=owner).json()["needsRender"] is False
    tracks[0]["endSeconds"] = 11
    edited = client.put(url, json=body, headers=owner).json()
    assert edited["needsRender"] is True and edited["mediaUrl"]
    assert edited["mediaFormat"] == fmt


def test_song_in_use_cannot_be_deleted(client, owner, songs):
    r = client.delete(f"/api/remix/songs/{songs['a']['id']}", headers=owner)
    assert r.status_code == 409 and "used in a remix" in r.json()["message"]
    assert client.delete(f"/api/remix/songs/{songs['z']['id']}", headers=owner).status_code == 200


def test_cancel_and_restart(client, owner, songs, monkeypatch):
    slow = remix_render.build_command

    def slowed(sections, output, video):  # read inputs at normal speed, so there is time to cancel
        args = slow(sections, output, video)
        at = args.index("-ss")
        return [*args[:at], "-re", *args[at:]]

    monkeypatch.setattr(remix_render, "build_command", slowed)
    tracks = [section(songs["a"], 0, 18), section(songs["b"], 0, 10)]
    remix = client.post("/api/remix/remixes", json={"title": "c", "tracks": tracks}, headers=owner).json()
    url = f"/api/remix/remixes/{remix['id']}"
    client.post(f"{url}/render", headers=owner)
    deadline = time.time() + 20
    while client.get(url, headers=owner).json()["status"] != "rendering" and time.time() < deadline:
        time.sleep(0.05)
    time.sleep(0.5)
    assert client.put(url, json={"title": "d", "tracks": tracks}, headers=owner).status_code == 409
    assert client.post(f"{url}/cancel", headers=owner).json()["status"] == "draft"
    monkeypatch.setattr(remix_render, "build_command", slow)
    client.post(f"{url}/render", headers=owner)  # straight away
    assert wait(client, owner, url, RENDERING)["status"] == "ready"
    assert not list(remix_worker.remix_path("x").parent.glob("*.partial*"))


def test_tempo_match_changes_length(tmp_path, sources):
    sections = [
        Section(sources / "aaaaaaaaaaa.mp4", True, 0, 10, bpm=100),
        Section(sources / "bbbbbbbbbbb.mp4", True, 0, 10, bpm=95),
    ]
    remix_render.apply_tempo_match(sections)
    assert remix_render.total_length(sections) == pytest.approx(10 + 9.5)
    out = tmp_path / "o.mp3"
    subprocess.run(remix_render.build_command(sections, out, False), check=True, capture_output=True)
    length = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(out)],
        capture_output=True, text=True,
    ).stdout  # fmt: skip
    assert float(length) == pytest.approx(19.5, abs=0.1)


# --- Songs from files on this computer ---------------------------------------------


def make_file(path, seconds=12, freq=500):
    """A file of the type its name says. Audio types get cover art where that is common."""
    codecs = {
        ".mp3": "-c:a libmp3lame", ".m4a": "-c:a aac", ".wav": "-c:a pcm_s16le", ".flac": "-c:a flac",
        ".ogg": "-c:a libvorbis", ".mp4": "-c:v libx264 -c:a aac", ".mov": "-c:v libx264 -c:a pcm_s16le",
        ".mkv": "-c:v mpeg4 -c:a flac", ".webm": "-c:v libvpx -c:a libopus",
    }[path.suffix].split()  # fmt: skip
    picture = ["-f", "lavfi", "-i", f"color=green:s=322x241:r=10:d={seconds}"] if "-c:v" in codecs else []
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine={freq}:d={seconds}", *picture, *codecs, str(path)],
        check=True,
    )  # fmt: skip
    return path


def add_file(client, headers, path, name=None, song_id=None):
    params, body = {"name": name or path.name}, path.read_bytes()
    if song_id:
        return client.put(f"/api/remix/songs/{song_id}/file", params=params, content=body, headers=headers)
    return client.post("/api/remix/songs/file", params=params, content=body, headers=headers)


def find(client, headers, song_id):
    return next(s for s in wait(client, headers, "/api/remix/songs", IMPORTING) if s["id"] == song_id)


@pytest.mark.parametrize("kind", ["mp3", "m4a", "wav", "flac", "ogg", "mp4", "mov", "mkv", "webm"])
def test_add_file(client, owner, tmp_path, kind):
    path = make_file(tmp_path / f"تیرے بغیر live.{kind}")
    r = add_file(client, owner, path)
    assert r.status_code == 202, r.text
    song = find(client, owner, r.json()["id"])
    assert song["status"] == "ready", song["error"]
    assert song["title"] == "تیرے بغیر live" and song["youtubeId"] is None
    assert song["durationSeconds"] == pytest.approx(12, abs=0.3) and len(song["waveform"]) == 800
    stored = remix_worker.song_path(uuid.UUID(song["id"]))
    codecs = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,pix_fmt", "-of", "csv=p=0", str(stored)],
        capture_output=True, text=True,
    ).stdout  # fmt: skip
    assert "aac" in codecs and ("h264" in codecs) == (kind in ("mp4", "mov", "mkv", "webm"))
    assert not remix_worker.upload_path(uuid.UUID(song["id"])).exists() and path.exists()


def test_bad_files_are_refused(client, owner, tmp_path, monkeypatch):
    text = tmp_path / "notes.mp3"
    text.write_text("not music")
    song = find(client, owner, add_file(client, owner, text).json()["id"])
    assert song["status"] == "failed" and "isn't an audio or video file" in song["error"]

    # A playlist must not make FFmpeg open the file it points to
    secret = make_file(tmp_path / "secret.mp3")
    for name, content in [
        ("a.mp3", f"#EXTM3U\n#EXT-X-TARGETDURATION:12\n#EXTINF:12,\n{secret}\n#EXT-X-ENDLIST\n"),
        ("b.mp3", f"ffconcat version 1.0\nfile '{secret}'\n"),
    ]:
        playlist = tmp_path / name
        playlist.write_text(content)
        assert find(client, owner, add_file(client, owner, playlist).json()["id"])["status"] == "failed"

    silent = tmp_path / "silent.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x64:d=3", str(silent)], check=True)
    song = find(client, owner, add_file(client, owner, silent).json()["id"])
    assert song["error"] == "This file has no sound."

    empty = tmp_path / "empty.mp3"
    empty.touch()
    assert add_file(client, owner, empty).status_code == 400
    assert add_file(client, owner, text, name="notes.txt").status_code == 415
    monkeypatch.setattr(remix_worker.settings, "MAX_DOWNLOAD_SIZE_MB", 0)
    big = add_file(client, owner, secret)
    assert big.status_code == 413 and "up to" in big.json()["message"]
    assert not list(remix_worker.upload_path(uuid.uuid4()).parent.glob("*.upload"))


def test_files_need_the_owner(client, tmp_path):
    path = make_file(tmp_path / "x.mp3")
    assert add_file(client, {}, path).status_code == 401
    other = sign_up(client, "third@example.com")
    assert add_file(client, other, path).status_code == 403


def test_file_song_comes_back_and_joins_a_remix(client, owner, songs, tmp_path):
    path = make_file(tmp_path / "mine.mp3", 12)
    song = find(client, owner, add_file(client, owner, path).json()["id"])
    url = f"/api/remix/songs/{song['id']}"
    assert add_file(client, owner, path, song_id=song["id"]).status_code == 409  # still there
    stored = remix_worker.song_path(uuid.UUID(song["id"]))
    old = time.time() - 25 * 3600
    os.utime(stored, (old, old))
    asyncio.run(remix_worker.expire_files())
    assert find(client, owner, song["id"])["status"] == "expired"
    assert "Choose the file again" in client.post(f"{url}/retry", headers=owner).json()["message"]

    add_file(client, owner, make_file(tmp_path / "other.mp3", 7), song_id=song["id"])
    wrong = find(client, owner, song["id"])
    assert wrong["status"] == "failed" and "different file" in wrong["error"] and not stored.exists()
    body = {"title": "Both", "outputFormat": "mp3", "tracks": [section(song, 1, 9, 2), section(songs["b"], 0, 6)]}
    remix = client.post("/api/remix/remixes", json=body, headers=owner)
    assert remix.status_code == 201  # a draft can hold a song without its file

    assert add_file(client, owner, path, song_id=song["id"]).status_code == 202
    assert find(client, owner, song["id"])["status"] == "ready"
    remix_url = f"/api/remix/remixes/{remix.json()['id']}"
    client.post(f"{remix_url}/render", headers=owner)
    done = wait(client, owner, remix_url, RENDERING)
    assert done["status"] == "ready" and done["outputDuration"] == pytest.approx(12, abs=0.2)
    assert add_file(client, owner, path, song_id=songs["b"]["id"]).status_code == 409  # from YouTube


def test_downloads_of_signed_in_people_go_to_the_bucket(client, owner, bucket, monkeypatch):
    async def fake(url, fmt, quality, progress_id):
        job = str(uuid.uuid4())
        path = settings.temp_path / f"{job}.{fmt}"
        path.write_bytes(b"x" * 2000)
        return {"job_id": job, "filename": f"My clip.{fmt}", "file_size": 2000, "title": "My clip",
                "thumbnail": None, "duration": 3}  # fmt: skip

    monkeypatch.setattr(download, "download_tiktok", fake)
    body = {"url": "https://www.tiktok.com/@a/video/1", "format": "mp4", "quality": "best"}

    def history():
        return client.get("/api/history", headers=owner).json()["items"]

    assert client.post("/api/download/start", json=body).status_code == 200
    assert not bucket.files  # nobody could find the copy of someone who isn't signed in

    for fmt in ("mp4", "mp3"):  # video and audio
        r = client.post("/api/download/start", json=body | {"format": fmt}, headers=owner)
        assert r.status_code == 200, r.text
        assert client.get(r.json()["downloadUrl"]).status_code == 200  # still sent straight away
    items = history()
    assert {i["format"] for i in items} == {"mp4", "mp3"}
    assert set(bucket.files) == {f"downloads/{i['id']}" for i in items}
    assert {n.split(".")[-1] for n in bucket.names.values()} == {"mp4", "mp3"}
    for item in items:
        assert item["expiresAt"]
        again = client.get(item["downloadUrl"], follow_redirects=False)
        assert again.status_code == 307 and item["id"] in again.headers["location"]

    # A link to something else doesn't open the bucket
    other = sign_media("songs/x.mp4", "x")
    assert client.get(f"/api/history/file/{other}").status_code == 404
    assert client.get("/api/history/file/nonsense").status_code == 403

    # Removing it from the history deletes the copy; someone else can't
    first, second = items
    stranger = sign_up(client, "stranger@example.com")
    assert client.delete(f"/api/history/{first['id']}", headers=stranger).status_code == 404
    assert len(bucket.files) == 2
    assert client.delete(f"/api/history/{first['id']}", headers=owner).status_code == 200
    assert list(bucket.files) == [f"downloads/{second['id']}"]

    bucket.age(f"downloads/{second['id']}", 10.1)
    client.portal.call(bucket_cleanup.sweep)
    assert not bucket.files
    (left,) = history()  # the history stays, without a file
    assert left["downloadUrl"] is None and left["expiresAt"] is None

    bucket.broken = True  # the download itself still works
    assert client.post("/api/download/start", json=body, headers=owner).status_code == 200
    assert history()[0]["downloadUrl"] is None


def test_database_out_of_reach_is_explained(client, monkeypatch):
    def refuse(*_, **__):
        raise TimeoutError

    monkeypatch.setattr(engine.sync_engine.dialect, "connect", refuse)
    r = client.post("/api/auth/login", json={"email": "a@b.co", "password": "secret123"})
    assert r.status_code == 503 and "Turn on your VPN" in r.json()["message"]


def test_finished_remixes_go_to_the_bucket(client, owner, songs, bucket):
    folder = remix_worker.remix_path("x").parent
    before = set(folder.glob("*"))
    tracks = [section(songs["a"], 0, 5), section(songs["b"], 0, 5)]
    body = {"title": "Kept", "outputFormat": "mp3", "tracks": tracks}
    url = f"/api/remix/remixes/{client.post('/api/remix/remixes', json=body, headers=owner).json()['id']}"

    def render():
        client.post(f"{url}/render", headers=owner)
        done = wait(client, owner, url, RENDERING)
        assert done["status"] == "ready", done
        return done

    done = render()
    assert done["outputSize"] == sum(bucket.files.values())
    days_left = (datetime.fromisoformat(done["expiresAt"]) - datetime.now(UTC)).total_seconds() / 86400
    assert days_left == pytest.approx(10, abs=0.01)
    assert set(folder.glob("*")) == before  # nothing is left on this machine
    (key,) = bucket.files
    played = client.get(done["mediaUrl"], follow_redirects=False)
    assert played.status_code == 307 and key in played.headers["location"] and "inline" in played.headers["location"]
    saved = client.get(done["mediaUrl"] + "?download=true", follow_redirects=False)
    assert "attachment" in saved.headers["location"] and "Kept.mp3" in saved.headers["location"]

    time.sleep(1.1)  # names have a time in seconds
    render()
    assert len(bucket.files) == 1 and key not in bucket.files  # replaced

    # A full or unreachable bucket leaves the file here, for the usual time
    bucket.files["someone else's file"] = 9_000_000_000
    time.sleep(1.1)
    done = render()
    assert client.get(done["mediaUrl"], follow_redirects=False).status_code == 200
    assert list(bucket.files) == ["someone else's file"]
    bucket.broken = True
    time.sleep(1.1)
    assert client.get(render()["mediaUrl"], follow_redirects=False).status_code == 200

    bucket.broken = False
    bucket.files.clear()
    time.sleep(1.1)
    render()
    assert len(bucket.files) == 1 and set(folder.glob("*")) == before

    # After 10 days it is gone, and the remix can be made again. Other files are left alone
    (key,) = bucket.files
    bucket.files["remixes/my own file.mp3"] = 5
    bucket.age(key, 9.9)
    bucket.age("remixes/my own file.mp3", 99)
    client.portal.call(bucket_cleanup.sweep)
    assert key in bucket.files
    bucket.age(key, 10.1)
    client.portal.call(bucket_cleanup.sweep)
    assert list(bucket.files) == ["remixes/my own file.mp3"]
    after = client.get(url, headers=owner).json()
    assert after["status"] == "draft" and after["mediaUrl"] is None and after["needsRender"]
    bucket.files.clear()

    render()
    assert len(bucket.files) == 1
    assert client.delete(url, headers=owner).status_code == 200
    assert not bucket.files


def test_files_are_deleted_after_a_while(client, owner, songs):
    """Runs last, because it removes the imported files."""
    ids = {k: songs[k]["id"] for k in "ab"}
    paths = {k: remix_worker.song_path(uuid.UUID(v)) for k, v in ids.items()}
    tracks = [section(songs["a"], 0, 5), section(songs["b"], 0, 5)]
    body = {"title": "Old", "outputFormat": "mp3", "tracks": tracks}
    url = f"/api/remix/remixes/{client.post('/api/remix/remixes', json=body, headers=owner).json()['id']}"
    client.post(f"{url}/render", headers=owner)
    made = wait(client, owner, url, RENDERING)
    assert made["status"] == "ready" and made["expiresAt"]
    output = max(remix_worker.remix_path("x").parent.glob("*.mp3"), key=lambda p: p.stat().st_mtime)
    stranger = output.parent / "my own file.mp3"
    stranger.write_bytes(b"keep")

    asyncio.run(remix_worker.expire_files())
    assert output.exists() and all(p.exists() for p in paths.values())  # too new

    old = time.time() - 25 * 3600
    for path in (output, stranger, paths["a"]):
        os.utime(path, (old, old))
    asyncio.run(remix_worker.expire_files())
    assert not output.exists() and not paths["a"].exists()
    assert paths["b"].exists() and stranger.exists()

    after = client.get(url, headers=owner).json()
    assert after["status"] == "draft" and after["mediaUrl"] is None and after["needsRender"]
    assert client.get(made["mediaUrl"]).status_code == 404
    library = {s["id"]: s for s in client.get("/api/remix/songs", headers=owner).json()}
    assert library[ids["a"]]["status"] == "expired" and library[ids["a"]]["mediaUrl"] is None

    assert client.put(url, json=body | {"title": "Still editable"}, headers=owner).status_code == 200
    refused = client.post(f"{url}/render", headers=owner)
    assert refused.status_code == 409 and "Import “Song a” again" in refused.json()["message"]
    again = {"songs": [{"youtubeId": "a" * 11, "title": "a"}]}
    assert len(client.post("/api/remix/songs", json=again, headers=owner).json()) == 1
    wait(client, owner, "/api/remix/songs", IMPORTING)
    client.post(f"{url}/render", headers=owner)
    assert wait(client, owner, url, RENDERING)["status"] == "ready"
