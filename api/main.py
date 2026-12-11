from typing import Annotated

from fastapi import Depends, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

import auth
import counter
import lessons
import problem
import services
from auth import AdminUser, CurrentUser, SessionDep
from config import settings
from graphql_api import graphql_app
from models import CourseLike, User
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
    StudentFields,
    StudentView,
)

app = problem.ProblemDetailsAPI(
    title="Course Catalog",
    docs_url=None if settings.production else "/docs",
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
        return await call_next(request)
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
app.include_router(lessons.router)
app.include_router(graphql_app, prefix="/graphql")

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
        {**course_view(record).model_dump(), "liked_by_me": liked}
    )


@app.get(
    "/health",
    response_model=Health,
    summary="Check database availability",
    responses=problem.documentation(503),
)
def read_health(db: SessionDep):
    db.scalar(select(1))
    return Health()


@app.get(
    "/me",
    response_model=Identity,
    summary="Read current identity",
    responses=problem.documentation(401, 503),
)
def read_me(user: CurrentUser):
    return user


@app.get(
    "/courses",
    response_model=list[CourseDetail],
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
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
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
    )
    response.headers["X-Total-Count"] = str(total)
    response.headers["Cache-Control"] = "private, no-store"
    return [course_detail(record, record.liked_by_me) for record in records]


@app.get(
    "/courses/{id}",
    response_model=CourseDetail,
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
    return course_detail(course, liked)


@app.post(
    "/courses/{id}/like",
    response_model=CourseView,
    summary="Like course",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def like_course(id: CourseId, db: SessionDep, user: CurrentUser):
    return course_view(services.like_course(db, user, id))


@app.delete(
    "/courses/{id}/like",
    response_model=CourseView,
    summary="Remove your like",
    responses=problem.documentation(401, 404, 422, 503),
)
def unlike_course(id: CourseId, db: SessionDep, user: CurrentUser):
    return course_view(services.unlike_course(db, user, id))


@app.post(
    "/courses",
    status_code=201,
    response_model=CourseView,
    summary="Create course",
    responses=problem.documentation(401, 403, 409, 422, 503),
)
def create_course(data: CreateCourse, db: SessionDep, _: AdminUser):
    return course_view(services.create_course(db, data.model_dump()))


@app.put(
    "/courses/{id}",
    response_model=CourseView,
    summary="Update course",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def update_course(id: CourseId, data: CourseFields, db: SessionDep, _: AdminUser):
    return course_view(services.update_course(db, id, data.model_dump()))


@app.delete(
    "/courses/{id}",
    status_code=204,
    summary="Delete course",
    responses=problem.documentation(401, 403, 404, 409, 422, 503),
)
def delete_course(id: CourseId, db: SessionDep, _: AdminUser):
    services.delete_course(db, id)


@app.post(
    "/students",
    status_code=201,
    response_model=StudentView,
    summary="Create student",
    responses=problem.documentation(401, 403, 409, 422, 503),
)
def create_student(data: StudentFields, db: SessionDep, _: AdminUser):
    return services.create_student(db, data.email, data.name)


@app.get(
    "/students/{id}",
    response_model=StudentView,
    summary="Read student profile",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def get_student(id: ObjectId, db: SessionDep, user: CurrentUser):
    return services.get_student(db, user, id)


@app.post(
    "/enrollments",
    status_code=201,
    response_model=EnrollmentView,
    summary="Enroll a student",
    responses=problem.documentation(401, 403, 404, 409, 422, 503),
)
def create_enrollment(data: EnrollmentInput, db: SessionDep, user: CurrentUser):
    return services.enroll(db, user, data.student_id, data.course_id)


@app.delete(
    "/enrollments/{id}",
    status_code=204,
    summary="Cancel enrollment",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def cancel_enrollment(id: ObjectId, db: SessionDep, user: CurrentUser):
    services.cancel_enrollment(db, user, id)


@app.get(
    "/enrollments",
    response_model=list[EnrollmentDetail],
    summary="List all enrollments",
    responses=problem.documentation(401, 403, 503),
)
def list_enrollments(db: SessionDep, _: AdminUser):
    return services.enrollment_details(db)


@app.get(
    "/students/{id}/enrollments",
    response_model=list[EnrollmentDetail],
    summary="List a student's enrollments",
    responses=problem.documentation(401, 403, 404, 422, 503),
)
def list_student_enrollments(id: ObjectId, db: SessionDep, user: CurrentUser):
    student = services.get_student(db, user, id)
    return services.enrollment_details(db, student.id)


@app.get(
    "/stats/courses",
    response_model=list[CourseStats],
    summary="Read enrollment counts",
    responses=problem.documentation(503),
)
def course_stats(db: SessionDep):
    return services.course_stats(db)
