import json
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    DATABASE_URL: str = "postgresql+asyncpg://postgres:password@localhost:5432/videosave"

    # Signs the logins. No default: anyone who knows the key can sign in as anyone.
    SECRET_KEY: str = Field(min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    # Websites that may use this API. A JSON list, or separated by commas.
    ALLOWED_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "https://tik-insta-video-down.vercel.app",
    ]

    TEMP_DIR: str = "/tmp/downloads"
    MAX_DOWNLOAD_SIZE_MB: int = 500  # of a song added from a file
    MAX_VIDEO_SIZE_MB: int = 2048  # of one download from a link
    CLEANUP_DELAY_SECONDS: int = 3600
    ANON_RATE_LIMIT_PER_HOUR: int = 30
    AUTH_RATE_LIMIT_PER_HOUR: int = 120

    # Remix studio. Files stay on this machine; only the listed accounts can use it.
    MEDIA_DIR: str = "media"
    MEDIA_KEEP_HOURS: float = 24  # then songs and remixes are deleted from MEDIA_DIR; 0 keeps them
    REMIX_OWNER_EMAILS: str = ""

    # Optional private Cloudflare R2 bucket for finished remixes and signed-in people's downloads
    R2_ENDPOINT_URL: str = ""
    R2_ACCESS_KEY_ID: str = ""
    R2_SECRET_ACCESS_KEY: str = ""
    R2_BUCKET: str = ""
    R2_MAX_GB: float = 9  # Cloudflare charges above 10 GB; nothing more is added beyond this
    R2_KEEP_DAYS: float = 10  # then files are deleted from the bucket for good; 0 keeps them

    TIKTOK_COOKIE_FILE: str | None = None
    TIKTOK_COOKIES: str | None = None
    YOUTUBE_COOKIE_FILE: str | None = None
    YOUTUBE_COOKIES: str | None = None
    INSTAGRAM_COOKIE_FILE: str | None = None
    INSTAGRAM_COOKIES: str | None = None
    VIMEO_COOKIE_FILE: str | None = None

    YOUTUBE_PO_TOKEN: str | None = None
    POT_PROVIDER_URL: str | None = None
    YOUTUBE_PROXY: str | None = None
    HTTP_PROXY: str | None = None
    HTTPS_PROXY: str | None = None

    @field_validator("SECRET_KEY")
    @classmethod
    def _not_an_example(cls, value: str) -> str:
        if value.startswith("replace-this"):
            raise ValueError("SECRET_KEY is still the example value. Set your own in backend/.env")
        return value

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def _parse_allowed_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            value = json.loads(value) if value.strip().startswith("[") else value.split(",")
        return [origin.strip().rstrip("/") for origin in value if origin.strip()]

    @property
    def temp_path(self) -> Path:
        return Path(self.TEMP_DIR)

    @property
    def media_path(self) -> Path:
        return Path(self.MEDIA_DIR).resolve()

    @property
    def r2_enabled(self) -> bool:
        return all((self.R2_ENDPOINT_URL, self.R2_ACCESS_KEY_ID, self.R2_SECRET_ACCESS_KEY, self.R2_BUCKET))

    @property
    def remix_owners(self) -> set[str]:
        return {e.strip().lower() for e in self.REMIX_OWNER_EMAILS.split(",") if e.strip()}


settings = Settings()
