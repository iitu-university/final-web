from collections import OrderedDict
from dataclasses import dataclass
from math import ceil
from threading import Lock
from time import monotonic

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError

from events import publish
from models import (
    Course,
    CourseLike,
    Enrollment,
    Favorite,
    Lesson,
    LessonProgress,
    Student,
    User,
)
from security import DUMMY_HASH, password_hash
from video_storage import remove_video

LOGIN_WINDOW_SECONDS = 900
LOGIN_FAILURE_LIMIT = 5
login_events: OrderedDict[str, list[float]] = OrderedDict()
login_lock = Lock()


class ServiceError(Exception):
    code: str
    message: str
    retry_after: int | None

    def __init__(
        self, code: str, message: str, *, retry_after: int | None = None
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.retry_after = retry_after


def require_user(user):
    if user is None:
        raise ServiceError("authentication-required", "Log in to your account")
    return user


def require_admin(user):
    user = require_user(user)
    if user.role != "admin":
        raise ServiceError("forbidden", "Access denied")
    return user


def can_access_student(user, student_id):
    return user is not None and (user.role == "admin" or user.student_id == student_id)


def require_student_access(user, student_id):
    require_user(user)
    if not can_access_student(user, student_id):
        raise ServiceError("forbidden", "Access denied")


def commit(db, errors):
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        constraint = error.orig.diag.constraint_name
        if constraint in errors:
            code, message = errors[constraint]
            raise ServiceError(code, message) from None
        raise


EMAIL_ERRORS = {
    "students_email_key": ("email-taken", "This email address is already in use"),
    "users_email_key": ("email-taken", "This email address is already in use"),
}


def create_student(db, email, name):
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise ServiceError("email-taken", "This email address is already in use")
    student = Student(email=email, name=name)
    db.add(student)
    commit(db, EMAIL_ERRORS)
    return student


def register(db, email, name, password):
    student = Student(email=email, name=name)
    try:
        db.add(student)
        db.flush()
        user = User(
            email=email,
            role="student",
            student_id=student.id,
            password_hash=password_hash.hash(password),
        )
        db.add(user)
        commit(db, EMAIL_ERRORS)
    except IntegrityError as error:
        db.rollback()
        if error.orig.diag.constraint_name == "students_email_key":
            raise ServiceError(*EMAIL_ERRORS["students_email_key"]) from None
        raise
    return user


def login(db, email, password):
    email = email.strip().lower()
    with login_lock:
        now = monotonic()
        while (
            login_events
            and next(iter(login_events.values()))[-1] <= now - LOGIN_WINDOW_SECONDS
        ):
            login_events.popitem(last=False)
        failures = [
            attempt
            for attempt in login_events.get(email, [])
            if attempt > now - LOGIN_WINDOW_SECONDS
        ]
        if len(failures) >= LOGIN_FAILURE_LIMIT:
            retry = max(1, ceil(failures[0] + LOGIN_WINDOW_SECONDS - now))
            raise ServiceError(
                "rate-limited", "Too many login attempts", retry_after=retry
            )
        user = (
            db.scalar(select(User).where(User.email == email))
            if len(email) <= 254
            else None
        )
        valid = password_hash.verify(
            password[:128], user.password_hash if user else DUMMY_HASH
        )
        if user is None or len(password) > 128 or not valid:
            login_events[email] = [*failures, monotonic()]
            login_events.move_to_end(email)
            raise ServiceError("invalid-credentials", "Incorrect email or password")
        login_events.pop(email, None)
        return user


@dataclass
class CourseRecord:
    course: Course
    enrolled_count: int
    lesson_count: int = 0
    duration_seconds: int = 0
    liked_by_me: bool = False
    is_favorite: bool | None = None


def course_query():
    enrollments = (
        select(Enrollment.course_id, func.count().label("total"))
        .group_by(Enrollment.course_id)
        .subquery()
    )
    lessons = (
        select(
            Lesson.course_id,
            func.count().label("total"),
            func.sum(Lesson.duration_seconds).label("duration"),
        )
        .where(Lesson.video_key.is_not(None))
        .group_by(Lesson.course_id)
        .subquery()
    )
    return (
        select(
            Course,
            func.coalesce(enrollments.c.total, 0),
            func.coalesce(lessons.c.total, 0),
            func.coalesce(lessons.c.duration, 0),
        )
        .outerjoin(enrollments, enrollments.c.course_id == Course.id)
        .outerjoin(lessons, lessons.c.course_id == Course.id)
    )


def list_courses(
    db,
    *,
    level=None,
    is_elective=None,
    q=None,
    sort="popular",
    page=1,
    page_size=20,
    viewer_id=None,
    student_id=None,
):
    filters = []
    if level is not None:
        filters.append(Course.level == level)
    if is_elective is not None:
        filters.append(Course.is_elective == is_elective)
    if q is not None:
        filters.append(Course.title.icontains(q, autoescape=True))
    total = db.scalar(select(func.count()).select_from(Course).where(*filters))
    if (page - 1) * page_size >= total:
        return [], total
    order = {
        "title": (Course.title, Course.id),
        "popular": (Course.likes.desc(), Course.title, Course.id),
    }
    query = course_query()
    if viewer_id is not None:
        liked = select(CourseLike.user_id).where(
            CourseLike.course_id == Course.id, CourseLike.user_id == viewer_id
        )
        query = query.add_columns(liked.exists())
    if student_id is not None:
        query = query.add_columns(
            select(Favorite.course_id)
            .where(Favorite.course_id == Course.id, Favorite.student_id == student_id)
            .exists()
        )
    results = db.execute(
        query.where(*filters)
        .order_by(*order[sort])
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return [CourseRecord(*row) for row in results], total


def get_course(db, course_id):
    query = (
        course_query()
        .where(Course.id == course_id)
        .execution_options(populate_existing=True)
    )
    row = db.execute(query).one_or_none()
    if row is None:
        raise ServiceError("course-not-found", "Course not found")
    return CourseRecord(*row)


def courses_by_id(db, ids):
    return {
        row[0].id: CourseRecord(*row)
        for row in db.execute(
            course_query().where(Course.id.in_(ids)),
        )
    }


def create_course(db, fields):
    course = Course(**fields)
    db.add(course)
    commit(
        db,
        {"courses_pkey": ("course-id-taken", "A course with this ID already exists")},
    )
    publish("course.updated", course.id)
    return CourseRecord(course, 0)


def update_course(db, course_id, fields):
    result = db.execute(
        update(Course)
        .where(Course.id == course_id)
        .values(**fields)
        .returning(Course.id)
    )
    if result.scalar_one_or_none() is None:
        raise ServiceError("course-not-found", "Course not found")
    db.commit()
    publish("course.updated", course_id)
    return get_course(db, course_id)


def lock_course(db, course_id):
    if (
        db.scalar(select(Course.id).where(Course.id == course_id).with_for_update())
        is None
    ):
        raise ServiceError("course-not-found", "Course not found")


def delete_course(db, course_id):
    lock_course(db, course_id)
    video_keys = db.scalars(
        select(func.coalesce(Lesson.video_key, Lesson.archived_video_key)).where(
            Lesson.course_id == course_id
        )
    ).all()
    try:
        removed = db.scalar(
            delete(Course).where(Course.id == course_id).returning(Course.id)
        )
    except IntegrityError as error:
        db.rollback()
        if error.orig.diag.constraint_name == "enrollments_course_id_fkey":
            raise ServiceError(
                "course-has-enrollments", "Students are enrolled in this course"
            ) from None
        raise
    if removed is None:
        raise ServiceError("course-not-found", "Course not found")
    db.commit()
    publish("course.deleted", course_id)
    for key in video_keys:
        remove_video(key)


def like_course(db, user, course_id):
    user = require_user(user)
    try:
        db.execute(
            insert(CourseLike)
            .values(course_id=course_id, user_id=user.id)
            .on_conflict_do_nothing(
                index_elements=[CourseLike.course_id, CourseLike.user_id]
            )
        )
    except IntegrityError as error:
        db.rollback()
        if error.orig.diag.constraint_name == "course_likes_course_id_fkey":
            raise ServiceError("course-not-found", "Course not found") from None
        raise
    db.commit()
    record = get_course(db, course_id)
    publish("course.liked", course_id, likes=record.course.likes)
    return record


def unlike_course(db, user, course_id):
    user = require_user(user)
    db.execute(
        delete(CourseLike).where(
            CourseLike.course_id == course_id, CourseLike.user_id == user.id
        )
    )
    db.commit()
    record = get_course(db, course_id)
    publish("course.liked", course_id, likes=record.course.likes)
    return record


def get_student(db, user, student_id):
    require_student_access(user, student_id)
    student = db.get(Student, student_id)
    if student is None:
        raise ServiceError("student-not-found", "Student not found")
    return student


def enroll(db, user, student_id, course_id):
    require_student_access(user, student_id)
    entry = Enrollment(student_id=student_id, course_id=course_id)
    db.add(entry)
    commit(
        db,
        {
            "enrollments_course_id_student_id_key": (
                "already-enrolled",
                "You are already enrolled in this course",
            ),
            "enrollments_student_id_fkey": ("student-not-found", "Student not found"),
            "enrollments_course_id_fkey": ("course-not-found", "Course not found"),
        },
    )
    publish("enrollment.created", course_id, enrolled=enrollment_count(db, course_id))
    return entry


def enrollment_count(db, course_id):
    return db.scalar(
        select(func.count())
        .select_from(Enrollment)
        .where(Enrollment.course_id == course_id)
    )


def cancel_enrollment(db, user, enrollment_id):
    require_user(user)
    entry = db.get(Enrollment, enrollment_id)
    if entry is None:
        raise ServiceError("enrollment-not-found", "Enrollment not found")
    require_student_access(user, entry.student_id)
    course_id = entry.course_id
    removed = db.scalar(
        delete(Enrollment)
        .where(Enrollment.id == enrollment_id)
        .returning(Enrollment.id)
    )
    if removed is None:
        raise ServiceError("enrollment-not-found", "Enrollment not found")
    db.commit()
    publish("enrollment.deleted", course_id, enrolled=enrollment_count(db, course_id))


def enrollments_query():
    return select(Enrollment).order_by(
        Enrollment.enrolled_at.desc(), Enrollment.id.desc()
    )


def list_enrollments(db, *, student_id=None, course_id=None, limit=20, page=1):
    query = enrollments_query()
    if student_id is not None:
        query = query.where(Enrollment.student_id == student_id)
    if course_id is not None:
        query = query.where(Enrollment.course_id == course_id)
    return list(db.scalars(query.offset((page - 1) * limit).limit(limit)))


def list_students(db, limit, page=1):
    return list(
        db.scalars(
            select(Student).order_by(Student.id).offset((page - 1) * limit).limit(limit)
        )
    )


def enrollment_details(student_id=None, course_id=None):
    query = (
        select(
            Enrollment.id,
            Enrollment.course_id,
            Course.title.label("course_title"),
            Enrollment.student_id,
            Student.name.label("student_name"),
            Enrollment.enrolled_at,
        )
        .join(Enrollment.course)
        .join(Enrollment.student)
        .order_by(Enrollment.id)
    )
    if student_id is not None:
        query = query.where(Enrollment.student_id == student_id)
    if course_id is not None:
        query = query.where(Enrollment.course_id == course_id)
    return query


def course_stats():
    return (
        select(
            Course.id.label("course_id"), func.count(Enrollment.id).label("enrolled")
        )
        .outerjoin(Course.enrollments)
        .group_by(Course.id)
        .order_by(func.count(Enrollment.id).desc(), Course.id)
    )


@dataclass
class Progress:
    completed_lesson_ids: list[int]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: int | None


def progress_by_enrollment(db, enrollment_ids):
    """One statement for all students/courses, including empty or draft-only courses."""
    rows = db.execute(
        select(Enrollment.id, Lesson.id, LessonProgress.completed_at)
        .join(Lesson, Lesson.course_id == Enrollment.course_id)
        .outerjoin(
            LessonProgress,
            (LessonProgress.lesson_id == Lesson.id)
            & (LessonProgress.student_id == Enrollment.student_id),
        )
        .where(Enrollment.id.in_(enrollment_ids), Lesson.video_key.is_not(None))
        .order_by(Enrollment.id, Lesson.position, Lesson.id)
    )
    result = {key: Progress([], 0, 0, 0, None) for key in enrollment_ids}
    for enrollment_id, lesson_id, completed_at in rows:
        progress = result[enrollment_id]
        progress.total_lessons += 1
        if completed_at is not None:
            progress.completed_lesson_ids.append(lesson_id)
            progress.completed_lessons += 1
        elif progress.next_lesson_id is None:
            progress.next_lesson_id = lesson_id
    for item in result.values():
        if item.total_lessons:
            item.percent = 100 * item.completed_lessons // item.total_lessons
    return result


def course_progress(db, user, course_id):
    if db.get(Course, course_id) is None:
        raise ServiceError("course-not-found", "Course not found")
    enrollment_id = db.scalar(
        select(Enrollment.id).where(
            Enrollment.course_id == course_id, Enrollment.student_id == user.student_id
        )
    )
    if enrollment_id is None:
        return Progress([], 0, 0, 0, None)
    return progress_by_enrollment(db, [enrollment_id])[enrollment_id]


def set_progress(db, user, lesson_id, completed):
    lesson = db.scalar(
        select(Lesson).where(Lesson.id == lesson_id).with_for_update(read=True)
    )
    if lesson is None or (not lesson.has_video and user.role != "admin"):
        raise ServiceError("lesson-not-found", "Lesson not found")
    enrollment_id = db.scalar(
        select(Enrollment.id)
        .where(
            Enrollment.course_id == lesson.course_id,
            Enrollment.student_id == user.student_id,
        )
        .with_for_update(read=True)
    )
    if user.role != "student" or enrollment_id is None:
        raise ServiceError("forbidden", "Only enrolled students can update progress")
    if completed:
        db.execute(
            insert(LessonProgress)
            .values(student_id=user.student_id, lesson_id=lesson_id)
            .on_conflict_do_nothing()
        )
    else:
        db.execute(
            delete(LessonProgress).where(
                LessonProgress.student_id == user.student_id,
                LessonProgress.lesson_id == lesson_id,
            )
        )
    progress = progress_by_enrollment(db, [enrollment_id])[enrollment_id]
    db.commit()
    return progress


def student_profile(user):
    if user.role != "student" or user.student_id is None:
        raise ServiceError("forbidden", "A student account is required")
    return user.student_id


def favorites(user):
    student_id = student_profile(user)
    return (
        select(Course.id, Course.title, Course.level, Course.credits)
        .join(Favorite, Favorite.course_id == Course.id)
        .where(Favorite.student_id == student_id)
        .order_by(Favorite.saved_at.desc(), Course.id)
    )


def set_favorite(db, user, course_id, saved):
    student_id = student_profile(user)
    lock_course(db, course_id)
    if saved:
        db.execute(
            insert(Favorite)
            .values(course_id=course_id, student_id=student_id)
            .on_conflict_do_nothing()
        )
    else:
        db.execute(
            delete(Favorite).where(
                Favorite.course_id == course_id, Favorite.student_id == student_id
            )
        )
    db.commit()


class UserRateLimit:
    """Rolling one-minute window shared by all assistant routes in this process."""

    def __init__(self, limit):
        self.limit = limit
        self.history = OrderedDict()
        self.lock = Lock()

    def check(self, user_id):
        with self.lock:
            now = monotonic()
            while self.history and next(iter(self.history.values()))[-1] <= now - 60:
                self.history.popitem(last=False)
            recent = [t for t in self.history.get(user_id, []) if t > now - 60]
            if len(recent) >= self.limit:
                raise ServiceError(
                    "rate-limited",
                    "Too many requests. Try again in a minute.",
                    retry_after=max(1, ceil(recent[0] + 60 - now)),
                )
            self.history[user_id] = [*recent, now]
            self.history.move_to_end(user_id)


assistant_limit = UserRateLimit(10)
