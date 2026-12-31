import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from app.utils.url_parser import detect_platform


def _check_url(value: str) -> str:
    link = value.strip()
    if "://" not in link:
        link = f"https://{link}"
    if not detect_platform(link):
        raise ValueError("Only TikTok, YouTube, Instagram and Vimeo links are supported.")
    return link


VideoUrl = Annotated[str, Field(max_length=2000), AfterValidator(_check_url)]
Email = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
]


class DownloadInfoRequest(BaseModel):
    url: VideoUrl


class FormatOption(BaseModel):
    id: str
    label: str
    format: str
    quality: str


class VideoInfoResponse(BaseModel):
    title: str
    thumbnail: str | None = None
    duration: int | None = None
    platform: str
    formats: list[FormatOption]
    uploader: str | None = None
    view_count: int | None = Field(default=None, alias="viewCount")

    model_config = ConfigDict(populate_by_name=True)


class DownloadStartRequest(BaseModel):
    url: VideoUrl
    format: Literal["mp4", "mp3"]
    # As offered by /info: a size, an MP3 bitrate or another sound type
    quality: str = Field(pattern=r"^(best|\d{3,4}p|128|192|320|m4a|wav|flac)$")
    # Chosen by the page, so it can ask how this download is going
    progress_id: uuid.UUID | None = Field(default=None, alias="progressId")

    model_config = ConfigDict(populate_by_name=True)


class DownloadProgressResponse(BaseModel):
    stage: Literal["starting", "downloading", "joining", "converting"] = "starting"
    percent: float | None = None  # empty while the size isn't known
    downloaded_bytes: int = Field(default=0, serialization_alias="downloadedBytes")
    total_bytes: int | None = Field(default=None, serialization_alias="totalBytes")
    speed: int | None = None  # bytes per second
    eta: int | None = None  # seconds


class DownloadStartResponse(BaseModel):
    job_id: str = Field(alias="jobId")
    download_url: str = Field(alias="downloadUrl")
    filename: str
    file_size: int | None = Field(default=None, alias="fileSize")
    title: str | None = None
    thumbnail: str | None = None

    model_config = ConfigDict(populate_by_name=True)


class UserRegisterRequest(BaseModel):
    email: Email
    password: str = Field(max_length=200)
    username: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None

    @field_validator("password")
    @classmethod
    def _long_enough(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("Password must be at least 8 characters")
        return value


class UserLoginRequest(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=255)]
    password: str = Field(max_length=200)


class UserResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    email: str
    username: str | None = None
    remix_enabled: bool = Field(default=False, alias="remixEnabled")


class TokenResponse(BaseModel):
    access_token: str = Field(alias="accessToken")
    token_type: str = Field(default="bearer", alias="tokenType")
    user: UserResponse

    model_config = ConfigDict(populate_by_name=True)


class MeResponse(BaseModel):
    user: UserResponse | None = None


class HistoryItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    platform: str
    video_title: str | None = Field(default=None, alias="videoTitle")
    thumbnail_url: str | None = Field(default=None, alias="thumbnailUrl")
    format: str
    quality: str | None = None
    file_size: int | None = Field(default=None, alias="fileSize")
    downloaded_at: datetime = Field(alias="downloadedAt")
    original_url: str = Field(alias="originalUrl")
    # Only while the bucket has a copy
    download_url: str | None = Field(default=None, alias="downloadUrl")
    expires_at: datetime | None = Field(default=None, alias="expiresAt")


class HistoryListResponse(BaseModel):
    items: list[HistoryItemResponse]
    total: int
    page: int
    page_size: int = Field(alias="pageSize")

    model_config = ConfigDict(populate_by_name=True)


class DownloadStatsResponse(BaseModel):
    total_downloads: int = Field(alias="totalDownloads")
    tiktok_downloads: int = Field(alias="tiktokDownloads")
    youtube_downloads: int = Field(alias="youtubeDownloads")
    instagram_downloads: int = Field(default=0, alias="instagramDownloads")
    downloads_today: int = Field(alias="downloadsToday")

    model_config = ConfigDict(populate_by_name=True)
