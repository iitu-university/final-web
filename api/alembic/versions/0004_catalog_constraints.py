"""Validate catalog data and normalize existing email addresses."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

CHECKS = (
    ("courses", "slug", "char_length(id) <= 64 AND id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'"),
    ("courses", "title", "char_length(title) BETWEEN 3 AND 120"),
    ("courses", "description", "char_length(description) <= 2000"),
    ("courses", "level", "level IN ('beginner', 'intermediate', 'advanced')"),
    ("students", "email_lowercase", "email = lower(email)"),
    ("users", "email_lowercase", "email = lower(email)"),
)
INDEXED = ("title", "level", "is_elective", "likes")


def upgrade():
    op.execute("UPDATE students SET email = lower(email) WHERE email <> lower(email)")
    op.execute("UPDATE users SET email = lower(email) WHERE email <> lower(email)")
    for table, name, condition in CHECKS:
        op.create_check_constraint(name, table, condition)
    for column in INDEXED:
        op.create_index(op.f(f"courses_{column}_idx"), "courses", [column])


def downgrade():
    for column in INDEXED:
        op.drop_index(op.f(f"courses_{column}_idx"), table_name="courses")
    for table, name, _ in reversed(CHECKS):
        op.drop_constraint(op.f(f"{table}_{name}_check"), table, type_="check")
