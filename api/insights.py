"""Admin analytics. All counts and rankings are computed in PostgreSQL."""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Response
from sqlalchemy import Date, cast, func, select

from auth import AdminUser, SessionDep
from models import Course, Enrollment, Lesson, LessonProgress
from pagination import Page
from problem import documentation
from schemas import WireModel

router = APIRouter(tags=["analytics"])


class Count(WireModel):
    label: str
    count: int


class Analytics(WireModel):
    by_day: list[Count]
    by_course: list[Count]
    most_liked: list[Count]
    most_completed: list[Count]


@router.get(
    "/admin/analytics",
    response_model=Analytics,
    summary="Read aggregate enrollment and completion statistics",
    responses=documentation(401, 403, 422, 503),
)
def analytics(db: SessionDep, _: AdminUser, response: Response, pagination: Page):
    response.headers["Cache-Control"] = "private, no-store"
    start = datetime.now(UTC).replace(
        hour=0, minute=0, second=0, microsecond=0
    ) - timedelta(days=29)
    day = cast(func.timezone("UTC", Enrollment.enrolled_at), Date)
    daily = dict(
        db.execute(
            select(day, func.count())
            .where(Enrollment.enrolled_at >= start)
            .group_by(day)
        ).all()
    )
    days = [(start + timedelta(days=n)).date() for n in range(30)]
    enrollments = func.count(Enrollment.id)
    by_course_query = (
        select(Course.title, enrollments)
        .outerjoin(
            Enrollment,
            (Enrollment.course_id == Course.id) & (Enrollment.enrolled_at >= start),
        )
        .group_by(Course.id)
        .order_by(enrollments.desc(), Course.id)
    )
    by_course = db.execute(pagination.query(db, by_course_query))
    popular = db.execute(
        select(Course.title, Course.likes)
        .order_by(Course.likes.desc(), Course.id)
        .limit(5)
    )
    completions = func.count(LessonProgress.student_id)
    lessons = db.execute(
        select(Course.title, Lesson.title, completions)
        .select_from(Lesson)
        .join(Course)
        .outerjoin(LessonProgress)
        .where(Lesson.video_key.is_not(None))
        .group_by(Course.id, Lesson.id)
        .order_by(completions.desc(), Lesson.id)
        .limit(5)
    )
    return Analytics(
        by_day=[Count(label=d.isoformat(), count=daily.get(d, 0)) for d in days],
        by_course=[Count(label=name, count=n) for name, n in by_course],
        most_liked=[Count(label=name, count=n) for name, n in popular],
        most_completed=[
            Count(label=f"{title} / {lesson}", count=n) for title, lesson, n in lessons
        ],
    )
