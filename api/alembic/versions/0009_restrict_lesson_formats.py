"""VID-01: keep legacy clips offline and accept only MP4 and WebM."""

from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

VIDEO_CHECK = (
    "(video_key IS NULL AND video_type IS NULL AND video_size IS NULL) OR "
    "(video_key IS NOT NULL AND video_type IS NOT NULL AND video_size IS NOT NULL "
    "AND video_type IN ('mp4', 'webm') AND video_size > 0)"
)


def upgrade() -> None:
    op.add_column("lessons", sa.Column("archived_video_key", sa.Text()))
    op.add_column("lessons", sa.Column("archived_video_size", sa.BigInteger()))
    op.execute(
        """UPDATE lessons
           SET archived_video_key = video_key, archived_video_size = video_size,
               video_key = NULL, video_type = NULL, video_size = NULL
           WHERE video_type = 'mov'"""
    )
    op.drop_constraint("video", "lessons", type_="check")
    op.create_check_constraint("video", "lessons", VIDEO_CHECK)


def downgrade() -> None:
    op.drop_constraint("video", "lessons", type_="check")
    op.create_check_constraint(
        "video", "lessons", VIDEO_CHECK.replace("'webm'", "'webm', 'mov'")
    )
    op.execute(
        """UPDATE lessons
           SET video_key = archived_video_key, video_size = archived_video_size,
               video_type = 'mov'
           WHERE archived_video_key IS NOT NULL AND video_key IS NULL"""
    )
    op.drop_column("lessons", "archived_video_size")
    op.drop_column("lessons", "archived_video_key")
