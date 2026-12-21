"""Public course representations, deterministic offline vectors and live SDK calls."""

import hashlib
import logging
import math
import re
from collections import Counter
from time import monotonic
from typing import Literal
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from ai_client import log_call, request_embedding
from config import settings
from db import SessionLocal
from models import Course, CourseEmbedding

logger = logging.getLogger("uvicorn.error")
STOP = set(
    "a an the to and in or of on is with from as your what i can do for by you how are at this my which course courses want learn about where does use using".split()
)
# A small, explicit vocabulary for reproducible offline demos. Live uses the embedding model.
ALIASES = {
    "containers": "docker",
    "container": "docker",
    "containerization": "docker",
    "postgres": "postgresql",
    "databases": "database",
    "sql": "database",
    "versioning": "git",
    "commits": "git",
    "branches": "git",
    "layouts": "interface",
    "ux": "interface",
    "wireframes": "interface",
    "reactjs": "react",
    "scripting": "python",
    "optimization": "linear",
    "graphs": "algorithms",
    "algorithm": "algorithms",
}


def tokens(text: str) -> list[str]:
    words = (match.group() for match in re.finditer(r"[^\W_]+", text.casefold()))
    return [ALIASES.get(word, word) for word in words if word not in STOP]


def mock_embedding(text: str) -> list[float]:
    vector = [0.0] * settings.embedding_dimensions
    for word, count in Counter(tokens(text)).items():
        digest = hashlib.sha256(word.encode()).digest()
        index = int.from_bytes(digest[:8], "big") % len(vector)
        vector[index] += (1 if digest[8] & 1 else -1) * math.sqrt(count)
    return vector


def cosine(a: list[float], b: list[float]) -> float:
    norm = math.hypot(*a) * math.hypot(*b)
    if not norm:
        return 0.0
    return max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b, strict=True)) / norm))


def uses_gemini_embedding_2() -> bool:
    return (
        settings.ai_mode == "live" and settings.embedding_model == "gemini-embedding-2"
    )


def embed(
    text: str, *, kind: Literal["search", "question", "document"] = "search"
) -> list[float]:
    started = monotonic()
    used = 0
    try:
        if settings.ai_mode == "mock":
            return mock_embedding(text)
        if uses_gemini_embedding_2() and kind != "document":
            task = "question answering" if kind == "question" else "search result"
            text = f"task: {task} | query: {text}"
        values, used = request_embedding(text)
        return values
    finally:
        log_call(settings.embedding_model, started, used)


def public_courses():
    return select(
        Course.id, Course.title, Course.description, Course.level, Course.credits
    )


def document(row) -> str:
    if uses_gemini_embedding_2():
        return f"title: {row.title} | text: {row.description}\n{row.level}"
    return "\n".join((row.title, row.description, row.level))


def fingerprint(row) -> str:
    return hashlib.sha256(document(row).encode()).hexdigest()


def current(row, index) -> bool:
    return (
        index is not None
        and index.model == settings.embedding_model
        and len(index.embedding) == settings.embedding_dimensions
        and index.content_hash == fingerprint(row)
    )


def index_course(course_id: str) -> bool:
    # No transaction or row lock is held while waiting for the provider.
    with SessionLocal() as db:
        row = db.execute(public_courses().where(Course.id == course_id)).one_or_none()
        if row is None or current(row, db.get(CourseEmbedding, course_id)):
            return False
        digest = fingerprint(row)
        db.rollback()
        values = embed(document(row), kind="document")
        latest = db.execute(
            public_courses().where(Course.id == course_id).with_for_update()
        ).one_or_none()
        if latest is None or fingerprint(latest) != digest:
            return False
        fields = dict(
            content_hash=digest,
            model=settings.embedding_model,
            embedding=values,
            updated_at=func.now(),
        )
        db.execute(
            insert(CourseEmbedding)
            .values(course_id=course_id, **fields)
            .on_conflict_do_update(
                index_elements=[CourseEmbedding.course_id], set_=fields
            )
        )
        db.commit()
        return True


def refresh_embedding(course_id: str) -> None:
    try:
        index_course(course_id)
    except Exception as error:
        # The course commit is independent; reindex.py can repair this later.
        logger.warning("course indexing deferred kind=%s", type(error).__name__)


def ranked_courses(db, vector, *, query=None, exclude=None):
    rows = db.execute(
        public_courses()
        .add_columns(CourseEmbedding)
        .join(CourseEmbedding, CourseEmbedding.course_id == Course.id)
    )
    matches = []
    words = (
        set(tokens(query)) if query is not None and settings.ai_mode == "mock" else None
    )
    for row in rows:
        index = row.CourseEmbedding
        if row.id == exclude or not current(row, index):
            continue
        # Refuse matches due solely to hash collisions in a small mock vector.
        if words is not None and words.isdisjoint(tokens(document(row))):
            continue
        score = cosine(vector, index.embedding)
        if query is None or score >= settings.search_min_score:
            matches.append((row, score))
    return sorted(matches, key=lambda pair: (-pair[1], pair[0].id))


def public_records(rows):
    return [
        {
            key: getattr(row, key)
            for key in ("id", "title", "description", "level", "credits")
        }
        for row in rows
    ]
