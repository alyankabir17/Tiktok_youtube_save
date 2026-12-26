"""Songs added from a file on this computer have no YouTube id

Revision ID: 003_local_songs
Revises: 002_remix
"""

import sqlalchemy as sa
from alembic import op

revision = "003_local_songs"
down_revision = "002_remix"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("songs", "youtube_id", existing_type=sa.String(20), nullable=True)


def downgrade() -> None:
    # Fails while such songs exist, rather than deleting them
    op.alter_column("songs", "youtube_id", existing_type=sa.String(20), nullable=False)
