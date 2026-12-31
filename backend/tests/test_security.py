import asyncio
import logging
import os
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi import HTTPException, Request
from fastapi.testclient import TestClient
from yt_dlp.utils import DownloadError

from app import database
from app.config import Settings, settings
from app.main import app
from app.middleware import rate_limiter
from app.models.user import User
from app.routers import download
from app.services import auth_service, instagram,youtube, ytdlp
from app.tasks import temp_cleanup
from app.utils.cookie_helper import cookie_options
from app.utils.errors import GENERIC, clean_error_message
from app.utils.url_parser import video_link

SECRET = "x" * 40


@pytest.fixture
def client():
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def test_a_link_cannot_lead_into_this_network():
    """consent.youtube.com forwards to any address, which yt-dlp used to open."""
    visits = []

    class Internal(BaseHTTPRequestHandler):
        def do_GET(self):
            visits.append(self.path)
            self.send_response(200)
            self.end_headers()

        do_HEAD = do_GET

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Internal)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    inside = f"http://127.0.0.1:{server.server_port}/admin"
    for link in (f"https://consent.youtube.com/m?continue={inside}", inside):
        with pytest.raises(DownloadError):
            ytdlp.extract(link, [ytdlp.options()])
    server.shutdown()
    assert visits == []


def test_site_certificates_are_checked():
    for attempt in youtube.attempts({}):
        assert not attempt.get("nocheckcertificate")


def test_one_video_from_a_playlist_and_no_live_streams():
    assert ytdlp.options()["noplaylist"] and ytdlp.options()["playlist_items"] == "1"
    assert ytdlp._one_video({"entries": [None, {"entries": [{"id": "a"}]}]}) == {"id": "a"}
    with pytest.raises(RuntimeError, match="no video"):
        ytdlp._one_video({"entries": []})
    with pytest.raises(RuntimeError, match="live stream"):
        ytdlp._one_video({"id": "a", "is_live": True})


def test_only_real_qualities_are_offered():
    def offered(*sizes):
        formats = youtube._formats({"formats": [{"width": w, "height": h} for w, h in sizes]})
        return [f["quality"] for f in formats if f["format"] == "mp4"]

    assert offered((640, 360), (1280, 720)) == ["720p", "360p"]
    assert offered((1080, 1920)) == ["1080p"]  # upright
    assert offered((1920, 800)) == ["1080p"]  # wide film
    assert offered() == ["best"]


@pytest.mark.parametrize("key", [None, "short", "replace-this-with-a-long-random-secret"])
def test_the_server_needs_its_own_secret_key(key):
    env = {k: v for k, v in os.environ.items() if k != "SECRET_KEY"} | ({"SECRET_KEY": key} if key else {})
    code = "from app.config import Settings; Settings(_env_file=None)"
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, cwd=os.getcwd())
    assert result.returncode != 0 and "SECRET_KEY" in result.stderr


def test_allowed_origins_formats():
    for value in ('["https://a.com/", "http://b.com"]', "https://a.com/, http://b.com"):
        parsed = Settings(_env_file=None, SECRET_KEY=SECRET, ALLOWED_ORIGINS=value)
        assert parsed.ALLOWED_ORIGINS == ["https://a.com", "http://b.com"]


def test_errors_do_not_give_away_internals(caplog):
    caplog.set_level(logging.CRITICAL)
    assert clean_error_message(FileNotFoundError("/home/me/secret")) == GENERIC
    proxy = DownloadError("\x1b[0;31mERROR:\x1b[0m [youtube] abc: Proxy http://me:pass@proxy.com failed (caused by X)")
    assert clean_error_message(proxy) == "Proxy http://proxy.com failed"
    assert clean_error_message(RuntimeError("/home/me/media/a.mp4: Invalid data")) == "a.mp4: Invalid data"
    assert clean_error_message(RuntimeError("See https://example.com/a/b")) == "See https://example.com/a/b"


def test_a_crash_is_not_described_to_the_visitor(client, monkeypatch, caplog):
    caplog.set_level(logging.CRITICAL)

    async def crash(_):
        raise ValueError("SELECT password_hash FROM users")

    monkeypatch.setattr(download, "get_download_stats", crash)
    answer = client.get("/api/download/stats")
    assert answer.status_code == 500 and "SELECT" not in answer.text


@pytest.mark.parametrize(
    "change",
    [{"url": "https://evil.com/youtube.com"}, {"url": "file:///etc/passwd"}, {"quality": "1080p]/../x"}, {"format": "exe"}],
)
def test_bad_download_requests_are_refused(client, change):
    body = {"url": "https://youtu.be/abcdefghijk", "format": "mp4", "quality": "720p"} | change
    assert client.post("/api/download/start", json=body).status_code == 422


def test_file_names_cannot_leave_the_download_folder(client):
    (settings.temp_path / "youtube_cookies.txt").write_text("secret")
    for job in ("youtube_cookies.txt", "..%2F..%2Fetc%2Fpasswd", str(uuid.uuid4())):
        assert client.get(f"/api/download/file/{job}").status_code in (404, 422)


def test_a_cookie_does_not_sign_anyone_in(client):
    """Otherwise other websites could use someone's account through their browser."""
    account = {"email": f"{uuid.uuid4().hex}@example.com", "password": "secret123"}
    answer = client.post("/api/auth/register", json=account)
    assert answer.status_code == 200, answer.text
    assert "set-cookie" not in answer.headers
    token = answer.json()["accessToken"]
    assert client.get("/api/auth/me", headers={"Cookie": f"access_token={token}"}).json()["user"] is None
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["user"]
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer nonsense"}).json()["user"] is None
    assert client.post("/api/auth/register", json=account).status_code == 400
    assert client.post("/api/auth/register", json=account | {"password": "short"}).status_code == 422


def test_old_downloads_are_deleted_even_after_a_restart():
    old, new = uuid.uuid4(), uuid.uuid4()
    keep = settings.temp_path / "something-else.mp4"
    files = {name: settings.temp_path / name for name in (f"{old}.mp4", f"{old}.f137.mp4.part", f"{new}.f1.mp4", f"{new}.mp4")}
    for path in (keep, *files.values()):
        path.write_text("x")
        os.utime(path, (time.time() - 7200,) * 2)
    os.utime(files[f"{new}.mp4"])  # still being worked on
    temp_cleanup.sweep()
    assert [name for name, path in files.items() if path.exists()] == [f"{new}.f1.mp4", f"{new}.mp4"]
    assert keep.exists()


def test_saved_cookies_are_private():
    text = ".youtube.com\tTRUE\t/\tTRUE\t0\tSID\tvalue"
    saved = cookie_options("youtube", None, text)["cookiefile"]
    assert os.stat(saved).st_mode & 0o077 == 0
    assert cookie_options("tiktok", None, text) == {}


@pytest.mark.parametrize(
    "url,encrypted",
    [
        ("postgresql+asyncpg://u:p@aws-0-x.pooler.supabase.com:5432/postgres", True),
        ("postgresql+asyncpg://u:p@10.1.2.3/db", True),
        ("postgresql+asyncpg://u:p@localhost:5432/db", False),
        ("postgresql+asyncpg://u:p@127.0.0.1:5432/db", False),
        ("postgresql+asyncpg://u:p@postgres:5432/db", False),
    ],
)
def test_a_database_on_the_internet_is_always_encrypted(url, encrypted):
    assert database.needs_encryption(url) is encrypted


def test_new_accounts_bring_no_extra_password_tries(monkeypatch):
    monkeypatch.setattr(settings, "ANON_RATE_LIMIT_PER_HOUR", 3)

    def request(user):
        token = auth_service.create_access_token(User(id=user))
        headers = [(b"authorization", f"Bearer {token}".encode())]
        return Request({"type": "http", "path": "/tries", "headers": headers, "client": ("10.9.9.9", 1)})

    for _ in range(3):
        asyncio.run(rate_limiter.check_sign_in_limit(request(uuid.uuid4())))
    with pytest.raises(HTTPException) as refused:
        asyncio.run(rate_limiter.check_sign_in_limit(request(uuid.uuid4())))
    assert refused.value.status_code == 429


def test_an_unknown_email_takes_as_long_as_a_known_one():
    hashed = auth_service.hash_password("right password")
    auth_service.verify_password("x", None)  # the first call also prepares the hash

    def seconds(value):
        start = time.perf_counter()
        assert not auth_service.verify_password("wrong password", value)
        return time.perf_counter() - start

    known, unknown = (min(seconds(value) for _ in range(3)) for value in (hashed, None))
    assert unknown > known / 2


def test_files_are_not_run_as_something_else(client):
    assert client.get("/api/health").headers["x-content-type-options"] == "nosniff"


def test_instagram_share_links_lead_to_the_post(monkeypatch):
    opened = []

    def leads_to(target):
        monkeypatch.setattr(instagram, "_forwards_to", lambda path: opened.append(path) or target)
        return asyncio.run(instagram._open_share_link("https://www.instagram.com/share/FXabc-1?x=1"))

    assert leads_to("https://www.instagram.com/reel/Dh_n-1/?evlk=abc&utm_source=x") == "https://www.instagram.com/reel/Dh_n-1/"
    assert leads_to("https://www.instagram.com/someone/p/Dh1/") == "https://www.instagram.com/someone/p/Dh1/"
    assert opened == ["/share/FXabc-1"] * 2
    for elsewhere in (
        "", "http://127.0.0.1/reel/a", "https://evil.com/reel/a", "https://www.instagram.com.evil.com/reel/a",
        "https://evil.com/?https://www.instagram.com/reel/a", "https://www.instagram.com/accounts/login/",
    ):  # fmt: skip
        with pytest.raises(RuntimeError, match="copy its link"):
            leads_to(elsewhere)
    opened.clear()
    direct = "https://www.instagram.com/reel/abc/"
    assert asyncio.run(instagram._open_share_link(direct)) == direct and not opened


IG, TT, YT = "https://www.instagram.com", "https://www.tiktok.com", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"


@pytest.mark.parametrize(
    "pasted,link",
    [
        ("https://www.instagram.com/reel/AB-c_1/?igsh=x", f"{IG}/reel/AB-c_1/"),
        ("instagram.com/some.user/p/ABc1?img_index=2", f"{IG}/p/ABc1/"),
        ("https://m.instagram.com/reels/ABc1", f"{IG}/reels/ABc1/"),
        ("https://instagr.am/p/ABc1/", f"{IG}/p/ABc1/"),
        ("https://www.instagram.com/tv/ABc1/", f"{IG}/tv/ABc1/"),
        ("https://www.instagram.com/share/reel/ABc1/?x=1", f"{IG}/share/reel/ABc1/"),
        ("https://l.instagram.com/?u=https%3A%2F%2Fwww.instagram.com%2Freel%2FABc1&e=x", f"{IG}/reel/ABc1/"),
        ("https://www.instagram.com/s/aGlnaGxpZ2h0OjE3OTAw?x=1", f"{IG}/stories/highlights/17900/"),
        ("https://www.instagram.com/stories/some.user/123/?x=1", f"{IG}/stories/some.user/123/"),
        ("https://www.tiktok.com/@a.b/video/123?is_from_webapp=1", f"{TT}/@a.b/video/123"),
        ("https://tiktok.com/@a/photo/123", f"{TT}/@a/video/123"),
        ("https://m.tiktok.com/v/123.html?x=1", f"{TT}/@/video/123"),
        ("https://www.tiktok.com/embed/v2/123", f"{TT}/@/video/123"),
        ("https://lite.tiktok.com/t/ZTa1/", f"{TT}/t/ZTa1/"),
        ("https://vm.tiktok.com/ZMa1/", "https://vm.tiktok.com/ZMa1/"),
        ("Look at this! https://vt.tiktok.com/ZSa1/ on TikTok", "https://vt.tiktok.com/ZSa1/"),
        ("https://www.youtube.com/watch?list=PL1&v=dQw4w9WgXcQ&t=4s", YT),
        ("HTTPS://YouTu.be/dQw4w9WgXcQ?si=a", YT),
        ("youtube.com/shorts/dQw4w9WgXcQ?feature=share", YT),
        ("https://www.youtube.com/live/dQw4w9WgXcQ", YT),
        ("https://music.youtube.com/watch?v=dQw4w9WgXcQ&si=a", YT),
        ("https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?rel=0", YT),
        ("https://www.youtube.com/attribution_link?a=x&u=%2Fwatch%3Fv%3DdQw4w9WgXcQ%26f%3D1", YT),
        ("https://www.youtube.com/playlist?list=PL_1-a&si=x", "https://www.youtube.com/playlist?list=PL_1-a"),
        ("https://vimeo.com/123/abc?share=copy", "https://vimeo.com/123/abc?share=copy"),
    ],
)
def test_every_kind_of_link_is_understood(pasted, link):
    assert video_link(pasted) == link
    assert video_link(link) == link


@pytest.mark.parametrize(
    "pasted",
    [
        "", "hello", "https://", "ftp://www.tiktok.com/@a/video/1", "http://127.0.0.1/reel/a", "https://evil.com/tiktok.com",
        "https://nottiktok.com/@a/video/1", "https://www.instagram.com/some.user/", "https://www.instagram.com/s/!!/",
        "https://www.instagram.com/reels/audio/1/", "https://l.instagram.com/?u=http%3A%2F%2F127.0.0.1%2Freel%2Fa",
        "https://l.instagram.com/?u=https%3A%2F%2Fl.instagram.com%2F", "https://l.instagram.com/",
        "https://www.tiktok.com/@a", "https://www.tiktok.com/@a/live", "https://www.tiktok.com/music/x-1",
        "https://www.youtube.com/@a", "https://www.youtube.com/watch?v=short", "https://consent.youtube.com/m?continue=http://127.0.0.1/",
        "https://www.youtube.com/attribution_link?u=http://127.0.0.1/", "http://[bad",
    ],
)  # fmt: skip
def test_other_links_are_refused(pasted):
    with pytest.raises(ValueError):
        video_link(pasted)
