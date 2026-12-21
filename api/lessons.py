import re
from typing import Annotated, BinaryIO
from uuid import uuid4

import anyio
from fastapi import APIRouter, Depends, Path, Query, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select

from auth import AdminUser, CurrentUser, SessionDep, get_optional_user
from config import settings
from events import publish
from services import course_progress, set_progress
from schemas import ProgressView, ProgressUpdate
from models import Course, Enrollment, Lesson, User
from pagination import Page
from problem import Problem, documentation
from schemas import (
    AdminLesson,
    AdminLessonSummary,
    CreateLesson,
    LessonDetail,
    LessonSummary,
    Slug,
    UpdateLesson,
)
from services import ServiceError, lock_course
from video_storage import logger, remove_video, video_path

router = APIRouter(tags=["Lessons & Progress"])
CourseId = Annotated[Slug, Path()]
LessonId = Annotated[int, Path(gt=0, le=2**63 - 1)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]
MIME_TYPES = {"mp4": "video/mp4", "webm": "video/webm"}
VIDEO_RESPONSES = {
    status: {
        "description": description,
        "content": {
            mime: {"schema": {"type": "string", "format": "binary"}}
            for mime in MIME_TYPES.values()
        },
    }
    for status, description in ((200, "Video file"), (206, "Partial video"))
}


def get_lesson(db: SessionDep, lesson_id: int) -> Lesson:
    lesson = db.get(Lesson, lesson_id)
    if lesson is None:
        raise ServiceError("lesson-not-found", "Lesson not found")
    return lesson


def lock_lesson(db: SessionDep, lesson: Lesson) -> Lesson:
    try:
        lock_course(db, lesson.course_id)
    except ServiceError as error:
        raise ServiceError("lesson-not-found", "Lesson not found") from error
    current = db.scalar(
        select(Lesson)
        .where(Lesson.id == lesson.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if current is None:
        raise ServiceError("lesson-not-found", "Lesson not found")
    return current


def require_lesson_access(db: SessionDep, lesson: Lesson, user: User) -> None:
    if user.role == "admin":
        return
    if not lesson.has_video:
        raise ServiceError("lesson-not-found", "Lesson not found")
    if lesson.is_preview:
        return
    enrolled = db.scalar(
        select(Enrollment.id).where(
            Enrollment.course_id == lesson.course_id,
            Enrollment.student_id == user.student_id,
        )
    )
    if enrolled is None:
        raise ServiceError("forbidden", "Enroll in the course to open this lesson")


@router.get(
    "/courses/{id}/lessons",
    response_model=list[AdminLessonSummary | LessonSummary],
    summary="List course lessons",
    responses=documentation(404, 422, 503),
)
def list_lessons(
    id: CourseId,
    db: SessionDep,
    user: OptionalUser,
    response: Response,
    pagination: Page,
    around_id: Annotated[int | None, Query(gt=0, le=2**63 - 1)] = None,
):
    if db.scalar(select(Course.id).where(Course.id == id)) is None:
        raise ServiceError("course-not-found", "Course not found")
    query = (
        select(Lesson)
        .where(Lesson.course_id == id)
        .order_by(Lesson.position, Lesson.id)
    )
    response.headers["Cache-Control"] = "private, no-store"
    admin = user is not None and user.role == "admin"
    if not admin:
        query = query.where(Lesson.video_key.is_not(None))
    schema = AdminLessonSummary if admin else LessonSummary
    if around_id is None:
        statement = pagination.query(db, query)
    else:
        # Locate the player within the visible outline, including at page boundaries.
        ranked = query.with_only_columns(
            Lesson.id,
            func.row_number().over(order_by=(Lesson.position, Lesson.id)).label("n"),
            func.count().over().label("total"),
        ).subquery()
        anchor = db.execute(
            select(ranked.c.n, ranked.c.total).where(ranked.c.id == around_id)
        ).one_or_none()
        if anchor is None:
            raise ServiceError("lesson-not-found", "Lesson not found")
        offset = max(0, anchor.n - 1 - pagination.size // 2)
        response.headers["X-Total-Count"] = str(anchor.total)
        response.headers["X-Page-Offset"] = str(offset)
        statement = query.offset(offset).limit(pagination.size)
    return [schema.model_validate(row) for row in db.scalars(statement)]


@router.post(
    "/courses/{id}/lessons",
    response_model=AdminLesson,
    status_code=201,
    summary="Create a draft lesson",
    responses=documentation(401, 403, 404, 422, 503),
)
def create_lesson(id: CourseId, data: CreateLesson, db: SessionDep, _: AdminUser):
    lock_course(db, id)
    position = data.position
    if position is None:
        position = (
            db.scalar(select(func.max(Lesson.position)).where(Lesson.course_id == id))
            or 0
        ) + 1
        if position > 2147483647:
            raise Problem(
                422,
                "validation-error",
                "Choose a lesson position explicitly",
                errors=[{"field": "position", "message": "Enter a valid position"}],
            )
    lesson = Lesson(
        course_id=id, position=position, **data.model_dump(exclude={"position"})
    )
    db.add(lesson)
    db.commit()
    publish("course.updated", lesson.course_id)
    return lesson


@router.get(
    "/lessons/{id}",
    response_model=AdminLesson | LessonDetail,
    summary="Read a lesson",
    responses=documentation(401, 403, 404, 422, 503),
)
def read_lesson(id: LessonId, db: SessionDep, user: CurrentUser):
    lesson = get_lesson(db, id)
    require_lesson_access(db, lesson, user)
    return (
        AdminLesson.model_validate(lesson)
        if user.role == "admin"
        else LessonDetail.model_validate(lesson)
    )


@router.put(
    "/lessons/{id}",
    response_model=AdminLesson,
    summary="Update a lesson",
    responses=documentation(401, 403, 404, 422, 503),
)
def update_lesson(id: LessonId, data: UpdateLesson, db: SessionDep, _: AdminUser):
    lesson = lock_lesson(db, get_lesson(db, id))
    for field, value in data.model_dump().items():
        setattr(lesson, field, value)
    db.commit()
    publish("course.updated", lesson.course_id)
    return lesson


@router.delete(
    "/lessons/{id}",
    status_code=204,
    summary="Delete a lesson and its video",
    responses=documentation(401, 403, 404, 422, 503),
)
def delete_lesson(id: LessonId, db: SessionDep, _: AdminUser):
    lesson = lock_lesson(db, get_lesson(db, id))
    key = lesson.video_key or lesson.archived_video_key
    db.delete(lesson)
    db.commit()
    remove_video(key)
    publish("course.updated", lesson.course_id)


def video_type(header: bytes) -> str:
    if header[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    if header[4:8] == b"ftyp" and header[8:12] != b"qt  ":
        return "mp4"
    raise ServiceError("unsupported-video-type", "Upload an MP4 or WebM video")


@router.put(
    "/lessons/{id}/video",
    response_model=AdminLesson,
    summary="Upload or replace a lesson video",
    responses=documentation(401, 403, 404, 413, 415, 422, 503),
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                mime: {"schema": {"type": "string", "format": "binary"}}
                for mime in ("application/octet-stream", *MIME_TYPES.values())
            },
        }
    },
)
async def upload_video(id: LessonId, request: Request, db: SessionDep, _: AdminUser):
    lesson = get_lesson(db, id)
    # Release the transaction before waiting for the incoming stream.
    course_id = lesson.course_id
    db.rollback()
    limit = settings.max_video_mb * 1024 * 1024
    length = request.headers.get("content-length", "")
    if length.isdecimal() and (len(length) > 20 or int(length) > limit):
        raise ServiceError(
            "video-too-large", f"Video exceeds the {settings.max_video_mb} MiB limit"
        )

    identifier = uuid4().hex
    temporary_key = f".{identifier}.upload"
    final_key = None
    committed = False
    size = 0
    header = bytearray()
    kind = None
    try:
        async with await anyio.open_file(video_path(temporary_key), "xb") as output:
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:
                    raise ServiceError(
                        "video-too-large",
                        f"Video exceeds the {settings.max_video_mb} MiB limit",
                    )
                if kind is None:
                    header.extend(chunk[: 12 - len(header)])
                    if len(header) == 12:
                        kind = video_type(header)
                await output.write(chunk)
        kind = kind or video_type(header)

        try:
            lock_course(db, course_id)
        except ServiceError as error:
            raise ServiceError("lesson-not-found", "Lesson not found") from error
        lesson = db.scalar(
            select(Lesson)
            .where(Lesson.id == id, Lesson.course_id == course_id)
            .with_for_update()
        )
        if lesson is None:
            raise ServiceError("lesson-not-found", "Lesson not found")
        previous_key = lesson.video_key or lesson.archived_video_key
        final_key = f"{identifier}.{kind}"
        video_path(temporary_key).rename(video_path(final_key))
        lesson.archived_video_key = lesson.archived_video_size = None
        lesson.video_key, lesson.video_type, lesson.video_size = final_key, kind, size
        db.commit()
        committed = True
        remove_video(previous_key)
        publish("course.updated", course_id)
        return lesson
    finally:
        remove_video(temporary_key)
        if not committed:
            remove_video(final_key)


def video_range(value: str | None, size: int) -> tuple[int, int, int]:
    if value is None:
        return 0, size - 1, 200
    match = re.fullmatch(r"bytes=([0-9]{0,20})-([0-9]{0,20})", value)
    if match and any(match.groups()):
        first, last = match.groups()
        if first:
            start = int(first)
            end = min(int(last), size - 1) if last else size - 1
        else:
            start, end = max(0, size - int(last)), size - 1
        if start <= end:
            return start, end, 206
    raise Problem(
        416,
        "range-not-satisfiable",
        "Requested video range is unavailable",
        headers={
            "Content-Range": f"bytes */{size}",
            "Accept-Ranges": "bytes",
            "Cache-Control": "private",
        },
    )


def stream_file(file: BinaryIO, start: int, length: int):
    with file:
        file.seek(start)
        while length:
            chunk = file.read(min(length, 1024 * 1024))
            if not chunk:
                break
            length -= len(chunk)
            yield chunk


@router.get(
    "/lessons/{id}/video",
    response_class=StreamingResponse,
    summary="Stream a lesson video",
    responses={**VIDEO_RESPONSES, **documentation(401, 403, 404, 416, 422, 503)},
)
def read_video(id: LessonId, request: Request, db: SessionDep, user: CurrentUser):
    lesson = get_lesson(db, id)
    require_lesson_access(db, lesson, user)
    key, kind, size = lesson.video_key, lesson.video_type, lesson.video_size
    if key is None or kind is None or size is None:
        raise ServiceError("video-not-found", "Video not found")
    try:
        file = video_path(key).open("rb")
    except FileNotFoundError:
        logger.warning("Video file missing for lesson %s", id)
        raise ServiceError("video-not-found", "Video not found") from None
    try:
        start, end, status = video_range(request.headers.get("range"), size)
    except Problem:
        file.close()
        raise
    length = end - start + 1
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if status == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(
        stream_file(file, start, length),
        status_code=status,
        headers=headers,
        media_type=MIME_TYPES[kind],
    )


@router.put(
    "/lessons/{id}/progress",
    response_model=ProgressView,
    summary="Mark or unmark your completed lesson",
    responses=documentation(401, 403, 404, 422, 503),
)
def mark_lesson(id: LessonId, data: ProgressUpdate, db: SessionDep, user: CurrentUser):
    return set_progress(db, user, id, data.completed)


@router.get(
    "/courses/{id}/progress",
    response_model=ProgressView,
    summary="Read your course progress",
    responses=documentation(401, 404, 422, 503),
)
def get_progress(id: CourseId, db: SessionDep, user: CurrentUser, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    return course_progress(db, user, id)
