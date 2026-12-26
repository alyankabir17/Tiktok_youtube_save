import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class ScanRequest(CamelModel):
    source: str = Field(min_length=2, max_length=500)


class FoundSong(CamelModel):
    youtube_id: str = Field(pattern=r"^[\w\-]{11}$")
    title: str = Field(min_length=1, max_length=500)
    channel: str | None = Field(default=None, max_length=255)
    duration_seconds: float | None = None


class ScanResult(FoundSong):
    in_library: bool


class ImportRequest(CamelModel):
    songs: list[FoundSong] = Field(min_length=1, max_length=100)


class SongResponse(FoundSong):
    id: uuid.UUID
    youtube_id: str | None  # none for a song added from a file
    status: str
    progress: int | None = None
    error: str | None
    file_size: int | None
    bpm: float | None
    loudness_lufs: float | None
    waveform: list[float] | None
    created_at: datetime
    media_url: str | None = None
    expires_at: datetime | None = None  # the file is deleted then, so download it before


class TrackInput(CamelModel):
    song_id: uuid.UUID
    start_seconds: float = Field(ge=0)
    end_seconds: float = Field(gt=0)
    crossfade_seconds: float = Field(default=0, ge=0, le=15)
    gain_db: float = Field(default=0, ge=-12, le=12)

    @model_validator(mode="after")
    def _long_enough(self):
        if self.end_seconds - self.start_seconds < 1:
            raise ValueError("Each section must be at least 1 second long")
        return self


class RemixInput(CamelModel):
    title: str = Field(min_length=1, max_length=200)
    output_format: Literal["mp4", "mp3"] = "mp4"
    match_tempo: bool = False
    tracks: list[TrackInput] = Field(max_length=10)


class TrackResponse(TrackInput):
    # Speed this section plays at after tempo matching; 1 means unchanged
    tempo_rate: float = 1


class RemixResponse(CamelModel):
    id: uuid.UUID
    title: str
    output_format: str
    match_tempo: bool
    status: str
    progress: int | None = None
    error: str | None
    needs_render: bool
    output_size: int | None
    output_duration: float | None
    created_at: datetime
    updated_at: datetime
    tracks: list[TrackResponse]
    # Of the finished file, which can differ from output_format after an edit
    media_format: Literal["mp4", "mp3"] | None = None
    media_url: str | None = None
    expires_at: datetime | None = None
