"""Real yt-dlp downloads from a small local web server, so nothing outside this computer is needed."""

import subprocess
import threading
import uuid
from functools import partial
from http.server import BaseHTTPRequestHandler, SimpleHTTPRequestHandler, ThreadingHTTPServer

import pytest
import yt_dlp
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.routers import download
from app.services import progress_manager, tiktok, ytdlp


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    folder = tmp_path_factory.mktemp("site")
    make = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i"]
    subprocess.run([*make, "testsrc=s=640x360:d=6", "-pix_fmt", "yuv420p", str(folder / "video.mp4")], check=True)
    subprocess.run([*make, "sine=d=6", "-c:a", "aac", "-b:a", "192k", str(folder / "sound.m4a")], check=True)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(folder / "video.mp4"), "-i", str(folder / "sound.m4a"),
         "-c", "copy", str(folder / "both.mp4")], check=True,
    )
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", folder
    server.shutdown()


@pytest.fixture
def seen(monkeypatch):
    """Every state a download goes through."""
    states = []
    update = progress_manager._update

    def record(job_id, **values):
        update(job_id, **values)
        states.append(dict(progress_manager.get(job_id)))

    monkeypatch.setattr(progress_manager, "_update", record)
    return states


def test_two_files_fill_the_bar_once(site, seen, tmp_path):
    base, folder = site
    sizes = [(folder / name).stat().st_size for name in ("video.mp4", "sound.m4a")]
    info = {
        "id": "x", "title": "x", "extractor": "test", "extractor_key": "Test", "webpage_url": base,
        "formats": [
            {"format_id": "v", "url": f"{base}/video.mp4", "ext": "mp4", "vcodec": "avc1", "acodec": "none", "height": 360, "filesize": sizes[0]},
            {"format_id": "a", "url": f"{base}/sound.m4a", "ext": "m4a", "vcodec": "none", "acodec": "mp4a", "filesize": sizes[1]},
        ],
    }
    job = uuid.uuid4()
    progress_manager.start(job)
    with yt_dlp.YoutubeDL({"quiet": True, "outtmpl": str(tmp_path / "out.%(ext)s"), "format": "bv+ba", "merge_output_format": "mp4"}) as ydl:
        progress_manager.watch(ydl, job)
        ydl.process_ie_result(info, download=True)

    percents = [s["percent"] for s in seen if s["stage"] == "downloading"]
    assert percents == sorted(percents) and percents[-1] == 100
    assert min(percents) < 50  # it does not jump straight to the end
    assert {s["total_bytes"] for s in seen if s["stage"] == "downloading"} == {sum(sizes)}
    assert seen[-1]["stage"] == "joining" and seen[-1]["percent"] is None
    assert (tmp_path / "out.mp4").exists()


def test_tiktok_mp3_can_be_downloaded(site, seen, monkeypatch):
    """The sound used to be saved as .mp3.mp3, where it could not be found."""
    base, _ = site
    job = uuid.uuid4()
    monkeypatch.setattr(ytdlp, "SITES", ["generic"])  # the stand-in site is not TikTok
    real = tiktok.download_tiktok
    monkeypatch.setattr(download, "download_tiktok", lambda url, *rest: real(f"{base}/both.mp4", *rest))
    with TestClient(app) as client:
        body = {"url": "https://www.tiktok.com/@a/video/1", "format": "mp3", "quality": "192", "progressId": str(job)}
        done = client.post("/api/download/start", json=body)
        assert done.status_code == 200, done.text
        assert done.json()["fileSize"] > 1000
        file = client.get(done.json()["downloadUrl"])
        assert file.status_code == 200 and len(file.content) == done.json()["fileSize"]
        assert [s["stage"] for s in seen][0] == "starting" and seen[-1]["stage"] == "converting"
        # Nothing is kept once it is over
        assert client.get(f"/api/download/progress/{job}").json()["stage"] == "starting"
        assert client.get("/api/download/progress/not-an-id").status_code == 422
    (settings.temp_path / f"{done.json()['jobId']}.mp3").unlink()


@pytest.mark.parametrize("size_known", [True, False])
def test_a_file_over_the_limit_stops_early(site, monkeypatch, size_known):
    sent = [0]

    class Big(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            if size_known:
                self.send_header("Content-Length", str(50 * 1024**2))
            self.end_headers()
            try:
                self.wfile.write((site[1] / "both.mp4").read_bytes()[:4096])
                for _ in range(50):
                    self.wfile.write(b"x" * 1024**2)
                    sent[0] += 1
            except OSError:
                pass  # the download was stopped

        def do_HEAD(self):
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Big)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(ytdlp, "SITES", ["generic"])
    monkeypatch.setattr(settings, "MAX_VIDEO_SIZE_MB", 5)
    real = tiktok.download_tiktok
    link = f"http://127.0.0.1:{server.server_port}/big.mp4"
    monkeypatch.setattr(download, "download_tiktok", lambda url, *rest: real(link, *rest))
    before = set(settings.temp_path.glob("*"))
    with TestClient(app) as client:
        body = {"url": "https://www.tiktok.com/@a/video/1", "format": "mp4", "quality": "best"}
        answer = client.post("/api/download/start", json=body)
    server.shutdown()
    assert answer.status_code == 400 and "too big" in answer.json()["message"], answer.text
    assert sent[0] < 25  # it did not fetch everything first
    assert set(settings.temp_path.glob("*")) == before  # and left nothing behind


def test_video_and_sound_count_together(site, tmp_path, monkeypatch):
    base, folder = site
    parts = [(folder / name).stat().st_size for name in ("video.mp4", "sound.m4a")]
    monkeypatch.setattr(settings, "MAX_VIDEO_SIZE_MB", (sum(parts) - 1000) / 1024**2)
    formats = [
        {"format_id": "v", "url": f"{base}/video.mp4", "ext": "mp4", "vcodec": "avc1", "acodec": "none"},
        {"format_id": "a", "url": f"{base}/sound.m4a", "ext": "m4a", "vcodec": "none", "acodec": "mp4a"},
    ]
    info = {"id": "x", "title": "x", "extractor": "test", "extractor_key": "Test", "webpage_url": base, "formats": formats}
    options = {"quiet": True, "outtmpl": str(tmp_path / "out.%(ext)s"), "format": "bv+ba"}
    with yt_dlp.YoutubeDL(options) as ydl, pytest.raises(ytdlp.TooBig):
        ytdlp._limit_size(ydl)
        ydl.process_ie_result(info, download=True)
