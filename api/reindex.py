"""AI-05. Rebuild only missing or stale vectors. Safe to run repeatedly."""

from sqlalchemy import select
from db import SessionLocal
from embeddings import index_course
from models import Course
from services import ServiceError


def main():
    with SessionLocal() as db:
        ids = db.scalars(select(Course.id).order_by(Course.id)).all()
    try:
        count = sum(index_course(course_id) for course_id in ids)
    except ServiceError:
        raise SystemExit(
            "Indexing unavailable. Check AI mode, model names and provider access."
        ) from None
    print(f"Updated {count} of {len(ids)} course embeddings.")


if __name__ == "__main__":
    main()
