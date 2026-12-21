from datetime import datetime
from typing import Annotated, Literal

from email_validator import EmailNotValidError, validate_email
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
)
from pydantic.alias_generators import to_camel

Level = Literal["beginner", "intermediate", "advanced"]
Sort = Literal["popular", "title"]
Slug = Annotated[
    str, StringConstraints(max_length=64, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
]
REGISTRATION_PASSWORD_MIN_LENGTH = 15
REGISTRATION_PASSWORD_MAX_LENGTH = 128


class WireModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
        extra="forbid",
    )


class CourseFields(WireModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(max_length=2000)
    credits: int = Field(gt=0, le=2147483647, strict=True)
    level: Level
    is_elective: bool


class CreateCourse(CourseFields):
    id: Slug


class CourseView(CreateCourse):
    likes: int
    enrolled_count: int
    lesson_count: int
    duration_seconds: int


class CourseDetail(CourseView):
    liked_by_me: bool
    is_favorite: bool | None = None


class StudentFields(WireModel):
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)
    ]
    email: str = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def normalize_valid_email(cls, value: str):
        try:
            # .test is reserved for example, QA and local demo addresses.
            return validate_email(
                value, check_deliverability=False, test_environment=True
            ).normalized.lower()
        except EmailNotValidError:
            raise ValueError("Enter a valid email address") from None


class Registration(StudentFields):
    password: SecretStr = Field(
        min_length=REGISTRATION_PASSWORD_MIN_LENGTH,
        max_length=REGISTRATION_PASSWORD_MAX_LENGTH,
    )


class Credentials(WireModel):
    email: str
    password: SecretStr


class StudentView(StudentFields):
    id: int


class EnrollmentInput(WireModel):
    student_id: int = Field(gt=0, le=2**63 - 1, strict=True)
    course_id: Slug


class EnrollmentView(EnrollmentInput):
    id: int
    enrolled_at: datetime


class EnrollmentDetail(EnrollmentView):
    course_title: str
    student_name: str


class Identity(WireModel):
    id: int
    email: str
    role: Literal["student", "admin"]
    student_id: int | None


class AccessToken(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class CourseStats(WireModel):
    course_id: str
    enrolled: int


class FieldError(BaseModel):
    field: str
    message: str


class ProblemView(BaseModel):
    type: str
    title: str
    status: int
    detail: str
    errors: list[FieldError] | None = None


LessonPosition = Annotated[int, Field(ge=1, le=2147483647, strict=True)]


class LessonFields(WireModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(max_length=2000)
    duration_seconds: int = Field(ge=1, le=21600, strict=True)
    is_preview: bool


class CreateLesson(LessonFields):
    is_preview: bool = False
    position: LessonPosition | None = None


class UpdateLesson(LessonFields):
    position: LessonPosition


class LessonSummary(WireModel):
    id: int
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


class LessonDetail(LessonSummary):
    description: str


class AdminLesson(LessonDetail):
    has_video: bool
    video_type: Literal["mp4", "webm"] | None
    video_size: int | None


class AdminLessonSummary(LessonSummary):
    has_video: bool
    video_type: Literal["mp4", "webm"] | None
    video_size: int | None


class ProgressUpdate(WireModel):
    completed: bool = Field(strict=True)


class ProgressView(WireModel):
    completed_lesson_ids: list[int]
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: int | None


class SavedCourse(WireModel):
    id: Slug
    title: str
    level: Level
    credits: int
