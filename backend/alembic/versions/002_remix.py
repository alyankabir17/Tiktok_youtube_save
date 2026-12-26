"""songs, remixes and remix tracks

Revision ID: 002_remix
Revises: 001_initial
Create Date: 2026-12-27
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "002_remix"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        "songs",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("youtube_id", sa.String(20), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("channel", sa.String(255)),
        sa.Column("duration_seconds", sa.Float()),
        sa.Column("status", sa.String(20), nullable=False, server_default="queued"),
        sa.Column("error", sa.String(500)),
        sa.Column("file_size", sa.BigInteger()),
        sa.Column("bpm", sa.Float()),
        sa.Column("loudness_lufs", sa.Float()),
        sa.Column("waveform", postgresql.JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "youtube_id", name="uq_songs_user_youtube"),
    )
    op.create_index("ix_songs_user_id", "songs", ["user_id"])

    op.create_table(
        "remixes",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("output_format", sa.String(10), nullable=False, server_default="mp4"),
        sa.Column("match_tempo", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("error", sa.String(500)),
        sa.Column("output_file", sa.String(100)),
        sa.Column("output_size", sa.BigInteger()),
        sa.Column("output_duration", sa.Float()),
        sa.Column("needs_render", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_remixes_user_id", "remixes", ["user_id"])

    op.create_table(
        "remix_tracks",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("remix_id", UUID, sa.ForeignKey("remixes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("song_id", UUID, sa.ForeignKey("songs.id"), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("start_seconds", sa.Float(), nullable=False),
        sa.Column("end_seconds", sa.Float(), nullable=False),
        sa.Column("crossfade_seconds", sa.Float(), nullable=False, server_default="0"),
        sa.Column("gain_db", sa.Float(), nullable=False, server_default="0"),
        sa.UniqueConstraint("remix_id", "position", name="uq_remix_tracks_position"),
    )
    op.create_index("ix_remix_tracks_song_id", "remix_tracks", ["song_id"])

    # Supabase serves the public schema over its own API. With row level security on and
    # no policies, only this backend's database user can read these tables.
    for table in ("users", "download_history", "songs", "remixes", "remix_tracks"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("remix_tracks")
    op.drop_table("remixes")
    op.drop_table("songs")
