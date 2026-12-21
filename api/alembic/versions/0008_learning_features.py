"""AI-05, FX-02, FR-08: index, favorites, analytics and demo seed marker."""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "favorites",
        sa.Column(
            "student_id",
            sa.BigInteger(),
            sa.ForeignKey("students.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "course_id",
            sa.Text(),
            sa.ForeignKey("courses.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "saved_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(op.f("favorites_course_id_idx"), "favorites", ["course_id"])
    op.create_index(op.f("enrollments_enrolled_at_idx"), "enrollments", ["enrolled_at"])
    op.create_table(
        "course_embeddings",
        sa.Column(
            "course_id",
            sa.Text(),
            sa.ForeignKey("courses.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("embedding", sa.ARRAY(sa.REAL()), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("char_length(content_hash) = 64", name="content_hash"),
        sa.CheckConstraint("cardinality(embedding) > 0", name="dimension"),
    )
    op.create_table("demo_seeds", sa.Column("name", sa.Text(), primary_key=True))


def downgrade() -> None:
    op.drop_table("demo_seeds")
    op.drop_table("course_embeddings")
    op.drop_index(op.f("enrollments_enrolled_at_idx"), table_name="enrollments")
    op.drop_table("favorites")
