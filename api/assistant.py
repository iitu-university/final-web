"""AI-01–07. Authenticated catalog search, recommendations and grounded answers."""

import json
import logging
import re
from collections.abc import Callable
from pathlib import Path
from time import monotonic
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    StringConstraints,
    ValidationError,
)
from sqlalchemy import select

from ai_client import client, log_call, request_json
from auth import CurrentUser, SessionDep
from config import settings
from embeddings import (
    cosine,
    current,
    document,
    embed,
    mock_embedding,
    public_courses,
    public_records,
    ranked_courses,
)
from models import Course, CourseEmbedding, Enrollment
from pagination import PageNumber, Pagination
from problem import Problem, documentation
from schemas import Slug, WireModel
from services import ServiceError, assistant_limit

router = APIRouter(tags=["catalog assistant"])
logger = logging.getLogger("uvicorn.error")
PROMPT = (Path(__file__).parent / "prompts" / "advisor.md").read_text()
NO_MATCH = "There are no suitable courses in the catalog"


def phrases(text: str) -> set[tuple[str, ...]]:
    """Compare six consecutive words, ignoring punctuation and spacing."""
    words = re.findall(r"\w+", text.casefold())
    return {tuple(words[i : i + 6]) for i in range(len(words) - 5)}


PRIVATE_PHRASES = phrases(PROMPT) - phrases(NO_MATCH)


def reject_prompt_echo(text: str) -> str:
    # A schema-valid free text field can still quote the system instruction.
    if not PRIVATE_PHRASES.isdisjoint(phrases(text)):
        raise ValueError("system instruction in output")
    return text


Text = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)
]
Reason = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=300),
    AfterValidator(reject_prompt_echo),
]


class Interests(WireModel):
    interests: Text


class Question(WireModel):
    question: Text


class Recommendation(WireModel):
    course_id: Slug
    reason: Reason


class Suggestions(WireModel):
    recommendations: list[Recommendation] = Field(min_length=1, max_length=5)

    @classmethod
    def for_catalog(cls, rows, retry: bool) -> dict:
        """Constrain generation to eligible IDs. Validate again on receipt."""
        schema = cls.model_json_schema()
        item = schema["$defs"]["Recommendation"]
        item["properties"]["courseId"] = {
            "type": "string",
            "enum": [row.id for row in rows],
        }
        schema["properties"]["recommendations"]["maxItems"] = (
            1 if retry else min(5, len(rows))
        )
        return schema


class Advice(Suggestions):
    mode: Literal["mock", "live"]
    model: str


class Hit(WireModel):
    course_id: Slug
    title: str
    score: float


class AnswerDraft(WireModel):
    answer: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=2000),
        AfterValidator(reject_prompt_echo),
    ]
    course_ids: list[str]


class Answer(WireModel):
    answer: str
    sources: list[Hit]


def identify(user: CurrentUser, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    assistant_limit.check(user.id)
    if settings.ai_mode == "live":
        client()
    return user


def generate[T: BaseModel](
    task: str, text: str, rows, schema: type[T], validate: Callable[[T], bool]
) -> T:
    """One retry only for malformed output. Never log text or SDK errors."""
    for attempt in range(2):
        started = monotonic()
        used = 0
        try:
            if settings.ai_mode == "mock":
                raw = mock_reply(task, text, rows)
            else:
                retry = attempt == 1
                raw, used = request_json(
                    PROMPT,
                    json.dumps(
                        {"task": task, "courses": public_records(rows), "retry": retry}
                    ),
                    json.dumps({"text": text}),
                    response_schema=(
                        Suggestions.for_catalog(rows, retry)
                        if schema is Suggestions
                        else schema.model_json_schema()
                    ),
                )
            parsed = schema.model_validate_json(raw)
            if validate(parsed):
                return parsed
            error = "invalid_selection"
        except ValidationError as exc:
            error = exc.errors(include_input=False)[0]["type"]
        except (ValueError, TypeError, AttributeError):
            error = "malformed_response"
        finally:
            log_call(settings.chat_model, started, used)
        logger.warning(
            "assistant task=%s attempt=%d validation=%s", task, attempt + 1, error
        )
    raise ServiceError(
        "ai-bad-response", "The assistant returned an invalid answer. Please try again."
    )


def mock_reply(task, text, rows):
    if task == "recommend":
        vector = mock_embedding(text)
        ranked = sorted(
            rows,
            key=lambda row: (-cosine(vector, mock_embedding(document(row))), row.id),
        )
        return json.dumps(
            {
                "recommendations": [
                    {
                        "courseId": row.id,
                        "reason": (
                            row.description.split("\n")[0].strip()
                            or f"{row.title} is a {row.level} course worth {row.credits} credits."
                        )[:300],
                    }
                    for row in ranked[:3]
                ]
            }
        )
    row = rows[0]
    return json.dumps(
        {
            "answer": f"{row.title}: {row.description.splitlines()[0] if row.description else row.level}"[
                :2000
            ],
            "courseIds": [row.id],
        }
    )


def hit(row, score) -> Hit:
    return Hit(course_id=row.id, title=row.title, score=round(score, 6))


def page_hits(rows, response: Response, page: int, size: int) -> list[Hit]:
    start, end = Pagination(response, page, size).bounds(len(rows))
    return [hit(course, score) for course, score in rows[start:end]]


HitPageSize = Annotated[int | None, Query(ge=1, le=10)]


@router.get(
    "/courses/{id}/similar",
    response_model=list[Hit],
    summary="Find similar courses using the stored index",
    responses=documentation(404, 422, 503),
)
def similar(
    id: Slug,
    db: SessionDep,
    response: Response,
    limit: Annotated[int, Query(ge=1, le=10)] = 4,
    page: PageNumber = 1,
    page_size: HitPageSize = None,
):
    row = db.execute(public_courses().where(Course.id == id)).one_or_none()
    if row is None:
        raise ServiceError("course-not-found", "Course not found")
    vector = db.get(CourseEmbedding, id)
    if vector is None or not current(row, vector):
        return page_hits([], response, page, page_size or limit)
    return page_hits(
        ranked_courses(db, vector.embedding, exclude=id),
        response,
        page,
        page_size or limit,
    )


@router.get(
    "/search",
    response_model=list[Hit],
    summary="Search catalog embeddings",
    responses=documentation(401, 422, 429, 503),
)
def search(
    db: SessionDep,
    q: Annotated[str, Query(min_length=2, max_length=200, pattern=r"^\s*\S.*\S\s*$")],
    response: Response,
    limit: Annotated[int, Query(ge=1, le=10)] = 5,
    page: PageNumber = 1,
    page_size: HitPageSize = None,
    user=Depends(identify),
):
    db.rollback()
    return page_hits(
        ranked_courses(db, embed(q), query=q), response, page, page_size or limit
    )


@router.post(
    "/ai/recommend",
    response_model=Advice,
    summary="Recommend courses outside your current enrollments",
    responses=documentation(401, 422, 429, 502, 503),
)
def recommend(data: Interests, db: SessionDep, user=Depends(identify)):
    query = public_courses().order_by(Course.id)
    if user.student_id is not None:
        enrolled = select(Enrollment.course_id).where(
            Enrollment.student_id == user.student_id
        )
        query = query.where(Course.id.not_in(enrolled))
    rows = db.execute(query).all()
    db.rollback()
    allowed = {row.id for row in rows}

    def valid(result: Suggestions) -> bool:
        ids = [item.course_id for item in result.recommendations]
        return len(ids) == len(set(ids)) and set(ids) <= allowed

    if not rows:
        message = "No new courses to recommend. Check My courses or try again later."
        raise Problem(
            422,
            "no-eligible-courses",
            message,
            errors=[{"field": "interests", "message": message}],
        )
    suggestions = generate(
        "recommend", data.interests, rows, Suggestions, valid
    ).recommendations
    return Advice(
        recommendations=suggestions, mode=settings.ai_mode, model=settings.chat_model
    )


@router.post(
    "/ai/ask",
    response_model=Answer,
    summary="Ask a question grounded in up to four catalog records",
    responses=documentation(401, 422, 429, 502, 503),
)
def ask(data: Question, db: SessionDep, user=Depends(identify)):
    db.rollback()
    vector = embed(data.question, kind="question")
    matches = ranked_courses(db, vector, query=data.question)[:4]
    if not matches:
        return Answer(answer=NO_MATCH, sources=[])
    rows = [row for row, _ in matches]
    sources = [hit(row, score) for row, score in matches]
    db.rollback()
    result = generate("ask", data.question, rows, AnswerDraft, lambda result: True)
    cited = [src for src in sources if src.course_id in result.course_ids]
    if not cited or result.answer == NO_MATCH:
        return Answer(answer=NO_MATCH, sources=[])
    return Answer(answer=result.answer, sources=cited)
