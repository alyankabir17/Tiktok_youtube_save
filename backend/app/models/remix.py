import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Song(Base):
    """A song from YouTube or from a file on this computer. Only details live here; the media file is temporary, in MEDIA_DIR."""

    __tablename__ = "songs"
    __table_args__ = (UniqueConstraint("user_id", "youtube_id", name="uq_songs_user_youtube"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # Empty for a song added from a file
    youtube_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    channel: Mapped[str | None] = mapped_column(String(255), nullable=True)
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    # queued -> downloading (YouTube only) -> analyzing -> ready, or failed. expired once the file has been deleted
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued", server_default="queued")
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    file_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    bpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    loudness_lufs: Mapped[float | None] = mapped_column(Float, nullable=True)
    waveform: Mapped[list[float] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Remix(Base):
    __tablename__ = "remixes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    output_format: Mapped[str] = mapped_column(String(10), nullable=False, default="mp4", server_default="mp4")
    match_tempo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    # draft -> queued -> rendering -> ready, or failed
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", server_default="draft")
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # The last finished render. It is kept while the remix is edited; needs_render marks it out of date.
    # A file name in MEDIA_DIR, or "r2:<file name>" when it is in the bucket (services/storage.py)
    output_file: Mapped[str | None] = mapped_column(String(100), nullable=True)
    output_size: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    output_duration: Mapped[float | None] = mapped_column(Float, nullable=True)
    needs_render: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    tracks: Mapped[list["RemixTrack"]] = relationship(
        back_populates="remix", cascade="all, delete-orphan", order_by="RemixTrack.position", lazy="selectin"
    )


class RemixTrack(Base):
    """One section of a song inside a remix. The same song can appear more than once."""

    __tablename__ = "remix_tracks"
    __table_args__ = (UniqueConstraint("remix_id", "position", name="uq_remix_tracks_position"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    remix_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("remixes.id", ondelete="CASCADE"), nullable=False
    )
    song_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("songs.id"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    start_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    end_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    # Overlap with the next section; ignored on the last one
    crossfade_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=0, server_default="0")
    gain_db: Mapped[float] = mapped_column(Float, nullable=False, default=0, server_default="0")

    remix: Mapped[Remix] = relationship(back_populates="tracks")
    song: Mapped[Song] = relationship(lazy="selectin")
