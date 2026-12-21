"""Strawberry GraphQL schema sharing the REST services and database."""

from collections import defaultdict
import logging
from datetime import datetime
from typing import Annotated

import strawberry
from fastapi import Depends
from starlette.routing import WebSocketRoute
from graphql import GraphQLError
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased
from strawberry.dataloader import DataLoader
from strawberry.extensions import (
    DisableIntrospection,
    MaskErrors,
    MaxAliasesLimiter,
    QueryDepthLimiter,
)
from strawberry.fastapi import BaseContext, GraphQLRouter
from strawberry.permission import BasePermission
from strawberry.types import Info

import services
from auth import SessionDep, get_optional_user
from config import settings
from models import Enrollment, Lesson, Student, User


def check_limit(limit: int, page: int) -> int:
    if page < 1:
        raise GraphQLError("page must be positive")
    if not 1 <= limit <= 100:
        raise GraphQLError("limit must be between 1 and 100")
    return limit


def parse_id(value: strawberry.ID) -> int:
    if not (value.isascii() and value.isdecimal() and len(value) <= 19):
        raise GraphQLError("Invalid ID")
    parsed = int(value)
    if not 1 <= parsed <= 2**63 - 1:
        raise GraphQLError("Invalid ID")
    return parsed


def should_mask(error: GraphQLError) -> bool:
    """Keep query validation and deliberate GraphQLErrors visible; hide crashes."""
    original = error.original_error
    return original is not None and not isinstance(original, GraphQLError)


def grouped_loader(db: Session, column, page: int, limit: int) -> DataLoader:
    """Apply a separate SQL window to each parent in a single batch."""
    model = column.class_
    offset = (page - 1) * check_limit(limit, page)

    async def load(keys):
        order = (
            (Lesson.position, Lesson.id)
            if model is Lesson
            else (Enrollment.enrolled_at.desc(), Enrollment.id.desc())
        )
        rank = func.row_number().over(partition_by=column, order_by=order)
        query = select(model, rank.label("rank")).where(column.in_(keys))
        if model is Lesson:
            query = query.where(Lesson.video_key.is_not(None))
        ranked = query.subquery()
        rows = db.scalars(
            select(aliased(model, ranked))
            .where(ranked.c.rank.between(offset + 1, offset + limit))
            .order_by(ranked.c.rank)
        )
        groups = defaultdict(list)
        for row in rows:
            groups[getattr(row, column.key)].append(row)
        return [groups[key] for key in keys]

    return DataLoader(load_fn=load)


class Context(BaseContext):
    def __init__(self, db: Session, user: User | None):
        super().__init__()
        self.db = db
        self.user = user

        async def load_courses(keys):
            records = services.courses_by_id(db, keys)
            return [as_course(records[key]) for key in keys]

        async def load_students(keys):
            rows = db.scalars(select(Student).where(Student.id.in_(keys)))
            by_id = {row.id: row for row in rows}
            return [by_id.get(key) for key in keys]

        async def load_counts(keys):
            counts = dict(
                db.execute(
                    select(Enrollment.student_id, func.count())
                    .where(Enrollment.student_id.in_(keys))
                    .group_by(Enrollment.student_id)
                ).all()
            )
            return [counts.get(key, 0) for key in keys]

        async def load_progress(keys):
            records = services.progress_by_enrollment(db, keys)
            return [records[key] for key in keys]

        self.enrollment_counts = DataLoader(load_fn=load_counts)
        self.progress_loader = DataLoader(load_fn=load_progress)
        self.course_loader = DataLoader(load_fn=load_courses)
        self.student_loader = DataLoader(load_fn=load_students)
        self.pages = {}

    def page_loader(self, column, page, limit):
        key = (column, page, limit)
        if key not in self.pages:
            self.pages[key] = grouped_loader(self.db, column, page, limit)
        return self.pages[key]


def get_context(
    db: SessionDep, user: Annotated[User | None, Depends(get_optional_user)]
) -> Context:
    return Context(db, user)


class IsAuthenticated(BasePermission):
    message = "Authentication required"

    def has_permission(self, source, info: Info, **kwargs) -> bool:
        return info.context.user is not None


class IsAdmin(BasePermission):
    message = "Admin role required"

    def has_permission(self, source, info: Info, **kwargs) -> bool:
        user = info.context.user
        return user is not None and user.role == "admin"


class IsSelfOrAdmin(BasePermission):
    message = "Not allowed to read this field"

    def has_permission(self, source, info: Info, **kwargs) -> bool:
        user = info.context.user
        return user is not None and services.can_access_student(user, int(source.id))


@strawberry.type(name="User")
class UserType:
    id: strawberry.ID
    email: str
    role: str
    student_id: strawberry.ID | None


@strawberry.type(name="Lesson")
class LessonType:
    id: strawberry.ID
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


@strawberry.type(name="Progress")
class ProgressType:
    completed_lesson_ids: list[strawberry.ID]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: strawberry.ID | None


@strawberry.type(name="Course")
class CourseType:
    id: strawberry.ID
    title: str
    description: str
    credits: int
    is_elective: bool
    likes: int
    level: str
    enrolled_count: int
    lessons_count: int
    duration_seconds: int

    @strawberry.field
    async def lessons(
        self, info: Info, page: int = 1, limit: int = 20
    ) -> list[LessonType]:
        rows = await info.context.page_loader(Lesson.course_id, page, limit).load(
            str(self.id)
        )
        return [
            LessonType(
                id=strawberry.ID(str(row.id)),
                title=row.title,
                position=row.position,
                duration_seconds=row.duration_seconds,
                is_preview=row.is_preview,
            )
            for row in rows
        ]

    @strawberry.field(permission_classes=[IsAdmin])
    async def enrollments(
        self, info: Info, page: int = 1, limit: int = 20
    ) -> list["EnrollmentType"]:
        return await info.context.page_loader(Enrollment.course_id, page, limit).load(
            str(self.id)
        )


def as_course(record):
    course = record.course
    return CourseType(
        id=strawberry.ID(course.id),
        title=course.title,
        description=course.description,
        credits=course.credits,
        is_elective=course.is_elective,
        likes=course.likes,
        level=course.level,
        enrolled_count=record.enrolled_count,
        lessons_count=record.lesson_count,
        duration_seconds=record.duration_seconds,
    )


def require_student_access(user, student_id):
    if not services.can_access_student(user, student_id):
        raise GraphQLError("Access denied", extensions={"code": "forbidden"})


@strawberry.type(name="Student")
class StudentType:
    id: strawberry.ID
    name: str
    email: str | None = strawberry.field(permission_classes=[IsSelfOrAdmin])

    @strawberry.field(permission_classes=[IsSelfOrAdmin])
    async def enrollment_count(self, info: Info) -> int:
        return await info.context.enrollment_counts.load(int(self.id))

    @strawberry.field
    async def enrollments(
        self, info: Info, page: int = 1, limit: int = 20
    ) -> list["EnrollmentType"]:
        require_student_access(info.context.user, int(self.id))
        return await info.context.page_loader(Enrollment.student_id, page, limit).load(
            int(self.id)
        )


@strawberry.type(name="Enrollment")
class EnrollmentType:
    id: strawberry.ID
    enrolled_at: datetime
    course_id: strawberry.Private[str]
    student_id: strawberry.Private[int]

    @strawberry.field
    async def progress(self, info: Info) -> ProgressType:
        require_student_access(info.context.user, self.student_id)
        return await info.context.progress_loader.load(int(self.id))

    @strawberry.field
    async def course(self, info: Info) -> CourseType:
        return await info.context.course_loader.load(self.course_id)

    @strawberry.field
    async def student(self, info: Info) -> StudentType:
        return await info.context.student_loader.load(self.student_id)


@strawberry.type
class UserError:
    code: str
    message: str


@strawberry.input
class EnrollInput:
    course_id: strawberry.ID
    student_id: strawberry.ID


@strawberry.type
class EnrollPayload:
    enrollment: EnrollmentType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


@strawberry.type
class LikePayload:
    course: CourseType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


def as_user_errors(err: services.ServiceError) -> list[UserError]:
    return [UserError(code=err.code, message=err.message)]


@strawberry.type
class Query:
    @strawberry.field(permission_classes=[IsAuthenticated])
    def me(self, info: Info) -> UserType:
        user = info.context.user
        return UserType(
            id=user.id, email=user.email, role=user.role, student_id=user.student_id
        )

    @strawberry.field
    def courses(
        self,
        info: Info,
        is_elective: bool | None = None,
        limit: int = 20,
        page: int = 1,
    ) -> list[CourseType]:
        records, _ = services.list_courses(
            info.context.db,
            is_elective=is_elective,
            page_size=check_limit(limit, page),
            page=page,
        )
        return [as_course(record) for record in records]

    @strawberry.field
    def course(self, info: Info, id: strawberry.ID) -> CourseType | None:
        try:
            return as_course(services.get_course(info.context.db, str(id)))
        except services.ServiceError as error:
            if error.code == "course-not-found":
                return None
            raise

    @strawberry.field(permission_classes=[IsAdmin])
    def students(self, info: Info, limit: int = 20, page: int = 1) -> list[StudentType]:
        return services.list_students(
            info.context.db, check_limit(limit, page), page=page
        )

    @strawberry.field
    def student(self, info: Info, id: strawberry.ID) -> StudentType | None:
        student_id = parse_id(id)
        require_student_access(info.context.user, student_id)
        return info.context.db.get(Student, student_id)

    @strawberry.field(permission_classes=[IsAdmin])
    def enrollments(
        self, info: Info, limit: int = 20, page: int = 1
    ) -> list[EnrollmentType]:
        return services.list_enrollments(
            info.context.db, limit=check_limit(limit, page), page=page
        )


@strawberry.type
class Mutation:
    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def enroll(self, info: Info, input: EnrollInput) -> EnrollPayload:
        try:
            enrollment = services.enroll(
                info.context.db,
                info.context.user,
                parse_id(input.student_id),
                str(input.course_id),
            )
        except services.ServiceError as err:
            if err.code == "forbidden":
                raise GraphQLError(
                    "Access denied", extensions={"code": "forbidden"}
                ) from None
            return EnrollPayload(user_errors=as_user_errors(err))
        return EnrollPayload(enrollment=enrollment)

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def like_course(self, info: Info, id: strawberry.ID) -> LikePayload:
        try:
            course = services.like_course(info.context.db, info.context.user, str(id))
        except services.ServiceError as err:
            return LikePayload(user_errors=as_user_errors(err))
        return LikePayload(course=as_course(course))

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def unlike_course(self, info: Info, id: strawberry.ID) -> LikePayload:
        try:
            course = services.unlike_course(info.context.db, info.context.user, str(id))
        except services.ServiceError as err:
            return LikePayload(user_errors=as_user_errors(err))
        return LikePayload(course=as_course(course))


extensions = [
    QueryDepthLimiter(max_depth=5),
    MaxAliasesLimiter(max_alias_count=10),
    MaskErrors(should_mask_error=should_mask),
]
if settings.production or not settings.graphql_introspection:
    extensions.append(DisableIntrospection())


class CatalogSchema(strawberry.Schema):
    @staticmethod
    def process_errors(errors, execution_context=None):
        for error in errors:
            if should_mask(error):
                logging.getLogger("uvicorn.error").error(
                    "graphql request error kind=%s",
                    type(error.original_error).__name__,
                )


schema = CatalogSchema(query=Query, mutation=Mutation, extensions=extensions)
graphql_app = GraphQLRouter(
    schema,
    context_getter=get_context,
    allow_queries_via_get=False,
    graphql_ide=None if settings.production else "graphiql",
)
graphql_app.routes[:] = [
    route for route in graphql_app.routes if not isinstance(route, WebSocketRoute)
]
