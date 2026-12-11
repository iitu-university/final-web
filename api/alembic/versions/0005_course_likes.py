"""Track one like per account and discard unattributed counts."""

from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "course_likes",
        sa.Column("course_id", sa.Text(), nullable=False),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("course_id", "user_id"),
    )
    op.create_index(op.f("course_likes_user_id_idx"), "course_likes", ["user_id"])
    op.drop_column("courses", "likes")


def downgrade() -> None:
    op.add_column(
        "courses",
        sa.Column("likes", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.execute("""
        UPDATE courses SET likes = (
            SELECT COUNT(*) FROM course_likes WHERE course_likes.course_id = courses.id
        )
    """)
    op.create_check_constraint(op.f("courses_likes_check"), "courses", "likes >= 0")
    op.create_index(op.f("courses_likes_idx"), "courses", ["likes"])
    op.drop_table("course_likes")
