"""Allow QuickTime MOV lesson videos."""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("video", "lessons", type_="check")
    op.create_check_constraint(
        "video",
        "lessons",
        "(video_key IS NULL AND video_type IS NULL AND video_size IS NULL) OR "
        "(video_key IS NOT NULL AND video_type IS NOT NULL AND video_size IS NOT NULL "
        "AND video_type IN ('mp4', 'webm', 'mov') AND video_size > 0)",
    )


def downgrade() -> None:
    op.drop_constraint("video", "lessons", type_="check")
    op.create_check_constraint(
        "video",
        "lessons",
        "(video_key IS NULL AND video_type IS NULL AND video_size IS NULL) OR "
        "(video_key IS NOT NULL AND video_type IS NOT NULL AND video_size IS NOT NULL "
        "AND video_type IN ('mp4', 'webm') AND video_size > 0)",
    )
