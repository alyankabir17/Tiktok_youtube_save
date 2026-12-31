import os
import tempfile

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
