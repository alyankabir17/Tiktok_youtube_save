import os
import tempfile
from datetime import UTC, datetime, timedelta

import pytest

# The API tests need a local PostgreSQL, for example:
#   docker run -d --rm -e POSTGRES_PASSWORD=test -e POSTGRES_DB=remix_test -p 127.0.0.1:55432:5432 postgres:16-alpine
# Set before the app is imported. The tests never touch the real database or media folder.
TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://postgres:test@127.0.0.1:55432/remix_test")
os.environ["DATABASE_URL"] = TEST_DB
os.environ["MEDIA_DIR"] = tempfile.mkdtemp(prefix="remix-test-")
os.environ["TEMP_DIR"] = tempfile.mkdtemp(prefix="remix-test-dl-")
os.environ["REMIX_OWNER_EMAILS"] = "owner@example.com"
os.environ["MEDIA_KEEP_HOURS"] = "24"
for name in ("R2_ENDPOINT_URL", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"):
    os.environ[name] = ""  # nor the real bucket
os.environ["SECRET_KEY"] = "only-for-tests-and-long-enough-to-be-accepted"
os.environ["AUTH_RATE_LIMIT_PER_HOUR"] = os.environ["ANON_RATE_LIMIT_PER_HOUR"] = "1000"


class FakeBucket:
    """Stands in for Cloudflare R2."""

    def __init__(self):
        self.files, self.names, self.stored, self.broken = {}, {}, {}, False

    def age(self, key, days):
        self.stored[key] = datetime.now(UTC) - timedelta(days=days)

    def get_paginator(self, _):
        return self

    def paginate(self, Bucket, Prefix):
        if self.broken:
            raise ConnectionError("unreachable")
        now = datetime.now(UTC)
        found = [(key, size) for key, size in self.files.items() if key.startswith(Prefix)]
        return [{"Contents": [{"Key": k, "Size": n, "LastModified": self.stored.get(k, now)} for k, n in found]}, {}]

    def upload_file(self, path, bucket, key, ExtraArgs, Callback, Config):
        self.files[key] = os.path.getsize(path)
        self.names[key] = ExtraArgs["ContentDisposition"]
        Callback(self.files[key])

    def delete_object(self, Bucket, Key):
        self.files.pop(Key, None)

    def generate_presigned_url(self, _, Params, ExpiresIn):
        return f"https://bucket.example/{Params['Key']}?{Params.get('ResponseContentDisposition', '')}"


@pytest.fixture
def bucket(monkeypatch):
    from app.config import settings
    from app.services import storage

    fake = FakeBucket()
    monkeypatch.setattr(storage, "_client", lambda: fake)
    for name in ("R2_ENDPOINT_URL", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"):
        monkeypatch.setattr(settings, name, "x")
    return fake
