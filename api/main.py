from typing import Annotated

from fastapi import Depends, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

import auth
import assistant
import insights
import realtime
import events
from embeddings import refresh_embedding
import counter
import lessons
import problem
import services
from auth import AdminUser, CurrentUser, SessionDep
from config import settings
from graphql_api import graphql_app
from models import CourseLike, Favorite, User
from pagination import Page, PageNumber, PageSize
from schemas import (
    CourseDetail,
    CourseFields,
    CourseStats,
    CourseView,
    CreateCourse,
    EnrollmentDetail,
    EnrollmentInput,
    EnrollmentView,
    Health,
    Identity,
    Level,
    Slug,
    Sort,
    SavedCourse,
    StudentFields,
    StudentView,
)

OPENAPI_TAGS = [
    {
        "name": "Authentication",
        "description": "Register new student accounts, obtain 15-minute Bearer JWT tokens, and inspect the current authenticated user.",
    },
    {
        "name": "Courses",
        "description": "Browse, filter, sort, and like courses. Administrators can create, update, and delete courses.",
    },
    {
        "name": "Lessons & Progress",
        "description": "Manage course lessons, upload and stream MP4/WebM videos with HTTP Range support, and track student completion progress.",
    },
    {
        "name": "Students & Enrollments",
        "description": "Manage student profiles, enroll in or cancel courses, and view public enrollment statistics.",
    },
    {
        "name": "Favorites",
        "description": "Personal course shortlist for authenticated students.",
    },
    {
        "name": "Catalog Assistant",
        "description": "Semantic search, personalized course recommendations, and grounded Q&A (mock mode or live Gemini). Shared limit: 10 requests/min per user.",
    },
    {
        "name": "Real-Time",
        "description": "Issue short-lived single-use tickets to open the `/ws` WebSocket channel for live course counter updates.",
    },
    {
        "name": "Analytics",
        "description": "Administrator-only SQL aggregate statistics for enrollments, likes, and lesson completions.",
    },
    {
        "name": "System",
        "description": "Service health and database readiness checks.",
    },
]

API_DESCRIPTION = (
    "REST API for browsing courses, watching protected video lessons, tracking progress, "
    "and using the catalog assistant.\n\n"
    "- **Authentication:** Pass a 15-minute JWT via `Authorization: Bearer <token>`.\n"
    "- **Errors:** All error responses follow RFC 9457 Problem Details (`application/problem+json`).\n"
    "- **Pagination:** List endpoints accept `page` (from 1) and `page_size` (1–100) and return `X-Total-Count`.\n"
    "- **GraphQL:** Available at `/graphql`."
)

app = problem.ProblemDetailsAPI(
    title="Course Catalog API",
    version="1.0.0",
    description=API_DESCRIPTION,
    openapi_tags=OPENAPI_TAGS,
    lifespan=events.lifespan,
    docs_url=None,
    redoc_url=None if settings.production else "/redoc",
    openapi_url=None if settings.production else "/openapi.json",
    responses=problem.documentation(500),
)
app.add_exception_handler(services.ServiceError, problem.handle_service_error)
app.add_exception_handler(problem.Problem, problem.handle_problem)
app.add_exception_handler(RequestValidationError, problem.handle_validation)
app.add_exception_handler(HTTPException, problem.handle_http)
app.add_exception_handler(OperationalError, problem.handle_database_error)


@app.middleware("http")
async def handle_unexpected_error(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    try:
        response = await call_next(request)
        if request.headers.get("authorization"):
            response.headers["Cache-Control"] = "private, no-store"
        return response
    except Exception as error:
        return await problem.handle_unexpected_error(request, error)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["Accept"],
    expose_headers=["X-Total-Count", "X-SQL-Queries"],
)
counter.install(app)
app.include_router(auth.router)
app.include_router(realtime.router)
app.include_router(assistant.router)
app.include_router(insights.router)
app.include_router(lessons.router)
app.include_router(graphql_app, prefix="/graphql")

if not settings.production:
    from scalar_fastapi import get_scalar_api_reference

    @app.get("/docs", include_in_schema=False)
    def scalar_docs():
        return get_scalar_api_reference(
            openapi_url=app.openapi_url or "/openapi.json",
            title=app.title,
        )

ObjectId = Annotated[int, Path(gt=0, le=2**63 - 1)]
CourseId = Annotated[Slug, Path()]
OptionalUser = Annotated[User | None, Depends(auth.get_optional_user)]


def course_view(record):
    data = CourseView.model_validate(
        {
            **{
                name: getattr(record.course, name) for name in CreateCourse.model_fields
            },
            "likes": record.course.likes,
            "enrolled_count": record.enrolled_count,
            "lesson_count": record.lesson_count,
            "duration_seconds": record.duration_seconds,
        }
    )
    return data


def course_detail(record, liked: bool) -> CourseDetail:
    return CourseDetail.model_validate(
        {
            **course_view(record).model_dump(),
            "liked_by_me": liked,
            "is_favorite": record.is_favorite,
        }
    )


@app.get(
    "/health",
    response_model=Health,
    tags=["System"],
    summary="Check database availability",
    responses=problem.documentation(503),
)
def read_health(db: SessionDep):
    db.scalar(select(1))
    return Health()


@app.get(
    "/me",
    response_model=Identity,
    tags=["Authentication"],
    summary="Read current identity",
    responses=problem.documentation(401, 503),
)
def read_me(user: CurrentUser):
    return user


@app.get(
    "/courses",
    response_model=list[CourseDetail],
    tags=["Courses"],
    summary="List courses",
    responses=problem.documentation(422, 503),
)
def list_courses(
    db: SessionDep,
    response: Response,
    user: OptionalUser,
    is_elective: bool | None = None,
    level: Level | None = None,
    sort: Sort = "popular",
    q: Annotated[str | None, Query(max_length=200)] = None,
    page: PageNumber = 1,
    page_size: PageSize = 20,
):
    records, total = services.list_courses(
        db,
        level=level,
        is_elective=is_elective,
        q=q,
        sort=sort,
        page=page,
        page_size=page_size,
        viewer_id=user.id if user is not None else None,
        student_id=user.student_id if user and user.role == "student" else None,
    )
    response.headers["X-Total-Count"] = str(total)
    response.headers["Cache-Control"] = "private, no-store"
    return [course_detail(record, record.liked_by_me) for record in records]


@app.get(
    "/courses/{id}",
    response_model=CourseDetail,
    tags=["Courses"],
    summary="Read course",
    responses=problem.documentation(404, 422, 503),
)
def get_course(
    id: CourseId,
    db: SessionDep,
    response: Response,
    user: OptionalUser,
):
    course = services.get_course(db, id)
    response.headers["Cache-Control"] = "private, no-store"
    liked = user is not None and db.get(CourseLike, (id, user.id)) is not None
    if user and user.role == "student" and user.student_id is not None:
        course.is_favorite = db.get(Favorite, (user.student_id, id)) is not None
    return course_detail(course, liked)


@app.post(
    "/courses/{id}/like",
    response_model=CourseView,
    tags=["Courses"],
    summary="Like course",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def like_course(id: CourseId, db: SessionDep, user: CurrentUser):
    return course_view(services.like_course(db, user, id))


@app.delete(
    "/courses/{id}/like",
    response_model=CourseView,
    tags=["Courses"],
    summary="Remove your like",
    responses=problem.documentation(401, 404, 422, 503),
)
def unlike_course(id: CourseId, db: SessionDep, user: CurrentUser):
    return course_view(services.unlike_course(db, user, id))


@app.post(
    "/courses",
    status_code=201,
    response_model=CourseView,
    tags=["Courses"],
    summary="Create course",
    responses=problem.documentation(401, 403, 409, 422, 503),
)
def create_course(data: CreateCourse, db: SessionDep, _: AdminUser):
    result = course_view(services.create_course(db, data.model_dump()))
    db.rollback()
    refresh_embedding(result.id)
    return result


@app.put(
    "/courses/{id}",
    response_model=CourseView,
    tags=["Courses"],
    summary="Update course",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def update_course(id: CourseId, data: CourseFields, db: SessionDep, _: AdminUser):
    result = course_view(services.update_course(db, id, data.model_dump()))
    db.rollback()  # Release the read transaction before calling the embedding provider.
    refresh_embedding(id)
    return result


@app.delete(
    "/courses/{id}",
    status_code=204,
    tags=["Courses"],
    summary="Delete course",
    responses=problem.documentation(401, 403, 404, 409, 422, 503),
)
def delete_course(id: CourseId, db: SessionDep, _: AdminUser):
    services.delete_course(db, id)


@app.post(
    "/students",
    status_code=201,
    response_model=StudentView,
    tags=["Students & Enrollments"],
    summary="Create student",
    responses=problem.documentation(401, 403, 409, 422, 503),
)
def create_student(data: StudentFields, db: SessionDep, _: AdminUser):
    return services.create_student(db, data.email, data.name)


@app.get(
    "/students/{id}",
    response_model=StudentView,
    tags=["Students & Enrollments"],
    summary="Read student profile",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def get_student(id: ObjectId, db: SessionDep, user: CurrentUser):
    return services.get_student(db, user, id)


@app.post(
    "/enrollments",
    status_code=201,
    response_model=EnrollmentView,
    tags=["Students & Enrollments"],
    summary="Enroll a student",
    responses=problem.documentation(401, 403, 404, 409, 422, 503),
)
def create_enrollment(data: EnrollmentInput, db: SessionDep, user: CurrentUser):
    return services.enroll(db, user, data.student_id, data.course_id)


@app.delete(
    "/enrollments/{id}",
    status_code=204,
    tags=["Students & Enrollments"],
    summary="Cancel enrollment",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def cancel_enrollment(id: ObjectId, db: SessionDep, user: CurrentUser):
    services.cancel_enrollment(db, user, id)


@app.get(
    "/enrollments",
    response_model=list[EnrollmentDetail],
    tags=["Students & Enrollments"],
    summary="List all enrollments",
    responses=problem.documentation(401, 403, 422, 503),
)
def list_enrollments(db: SessionDep, _: AdminUser, pagination: Page):
    return db.execute(pagination.query(db, services.enrollment_details())).all()


@app.get(
    "/students/{id}/enrollments",
    response_model=list[EnrollmentDetail],
    tags=["Students & Enrollments"],
    summary="List a student's enrollments",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def list_student_enrollments(
    id: ObjectId,
    db: SessionDep,
    user: CurrentUser,
    pagination: Page,
    course_id: Slug | None = None,
):
    student = services.get_student(db, user, id)
    query = services.enrollment_details(student.id, course_id)
    return db.execute(pagination.query(db, query)).all()


@app.get(
    "/stats/courses",
    response_model=list[CourseStats],
    tags=["Students & Enrollments"],
    summary="Read enrollment counts",
    responses=problem.documentation(422, 503),
)
def course_stats(db: SessionDep, pagination: Page):
    return db.execute(pagination.query(db, services.course_stats())).all()


@app.get(
    "/favorites",
    response_model=list[SavedCourse],
    tags=["Favorites"],
    summary="List your saved courses",
    responses=problem.documentation(401, 403, 422, 503),
)
def list_favorites(
    db: SessionDep, user: CurrentUser, response: Response, pagination: Page
):
    response.headers["Cache-Control"] = "private, no-store"
    return db.execute(pagination.query(db, services.favorites(user))).all()


@app.put(
    "/favorites/{id}",
    status_code=204,
    tags=["Favorites"],
    summary="Save a course to your favorites",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def save_favorite(id: CourseId, db: SessionDep, user: CurrentUser):
    services.set_favorite(db, user, id, True)


@app.delete(
    "/favorites/{id}",
    status_code=204,
    tags=["Favorites"],
    summary="Remove a course from your favorites",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def remove_favorite(id: CourseId, db: SessionDep, user: CurrentUser):
    services.set_favorite(db, user, id, False)
