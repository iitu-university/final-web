from pathlib import Path
from shutil import copyfile
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from db import SessionLocal
from models import Course, DemoSeed, Enrollment, Lesson, LessonProgress, Student, User
from video_storage import video_path, remove_video
from schemas import Registration
from services import password_hash
from settings import get_settings

COURSES = [
    (
        "operations-research",
        "Operations Research",
        "Formulate decision problems as mathematical models. Use linear programming to allocate limited resources, "
        "compare feasible solutions, and explain what changes when costs or constraints change.\n\n"
        "- Translate a planning problem into an objective and constraints.\n"
        "- Solve linear programming and transportation problems.\n"
        "- Interpret solutions and test their sensitivity to assumptions.",
        5,
        "intermediate",
        False,
    ),
    (
        "advanced-web-technology",
        "Advanced Web Technology",
        "Build a web application with a frontend, an API, and a database. "
        "Use server and client rendering where appropriate and connect the interface to real data.\n\n"
        "- Build pages and reusable components with React and Next.js.\n"
        "- Integrate REST and GraphQL endpoints.\n"
        "- Implement sign-in and course enrollment with access checks.",
        5,
        "advanced",
        False,
    ),
    (
        "advanced-database-theory",
        "Advanced Database Theory",
        "Study how relational databases store and retrieve data. "
        "Use PostgreSQL to compare query plans and see how indexes and transaction settings affect results.\n\n"
        "- Normalize a schema and enforce data integrity.\n"
        "- Read query plans and choose appropriate indexes.\n"
        "- Compare transaction isolation levels.",
        5,
        "advanced",
        False,
    ),
    (
        "algorithm-design-and-analysis",
        "Algorithm Design and Analysis",
        "Compare ways to solve computational problems and explain when each approach is appropriate. "
        "Analyze the time and memory costs of algorithms alongside their correctness.\n\n"
        "- Analyze running time using asymptotic notation.\n"
        "- Apply divide and conquer, greedy methods, and dynamic programming.\n"
        "- Design and evaluate algorithms for graph problems.",
        5,
        "advanced",
        False,
    ),
    (
        "exploratory-data-analysis",
        "Exploratory Data Analysis",
        "Investigate a dataset before choosing a statistical model. "
        "Use summary statistics and visualizations to find patterns, missing values, and possible data quality issues.\n\n"
        "- Clean data and examine missing values and outliers.\n"
        "- Visualize distributions and relationships between variables.\n"
        "- Write a short summary of findings and limitations.",
        5,
        "beginner",
        True,
    ),
    (
        "full-stack-development",
        "Full Stack Development",
        "Build a small application from the database up to the interface. "
        "Practice connecting components, endpoints, and persistent storage into one working project.\n\n"
        "- Model and store application data.\n"
        "- Connect frontend forms to backend endpoints.\n"
        "- Test and package the application for deployment.",
        5,
        "intermediate",
        True,
    ),
    (
        "web-foundations",
        "Web Development Foundations",
        "Build an accessible website with HTML and CSS. Practice using the same content on phones and larger screens.\n\n"
        "- Structure pages with semantic HTML.\n"
        "- Build responsive layouts with Flexbox and Grid.\n"
        "- Check keyboard navigation and visible focus states.",
        5,
        "beginner",
        False,
    ),
    (
        "python-practice",
        "Practical Python",
        "Write a Python program that reads, validates, and summarizes data. Break the work into small functions and test how it handles invalid input.\n\n"
        "- Choose appropriate collection types.\n"
        "- Read files and handle errors.\n"
        "- Write tests for normal and invalid inputs.",
        5,
        "beginner",
        False,
    ),
    (
        "interface-design",
        "Interface Design",
        "Design a course discovery flow from a sketch to a clickable prototype. Use typography and layout to make the next action clear.\n\n"
        "- Map the steps from browsing to enrollment.\n"
        "- Design reusable components and interaction states.\n"
        "- Test the prototype with a short usability session.",
        3,
        "beginner",
        True,
    ),
    (
        "web-security",
        "Web Security Essentials",
        "Study how web applications manage sessions and protect private data. Apply access checks to profiles and enrollments.\n\n"
        "- Explain the role of session cookies and access tokens.\n"
        "- Check ownership and permissions on the server.\n"
        "- Validate input and return useful error messages.",
        4,
        "intermediate",
        True,
    ),
    (
        "docker",
        "Docker and Compose",
        "Package a web application, its API, and a database as services that start together. Check how networking and storage behave when containers are replaced.\n\n"
        "- Write a Dockerfile with separate build and runtime stages.\n"
        "- Connect services and configure health checks.\n"
        "- Keep database data in a persistent volume.",
        3,
        "intermediate",
        True,
    ),
    (
        "git",
        "Teamwork with Git",
        "Follow a feature from a branch through review and integration. Practice keeping changes easy for teammates to understand and verify.\n\n"
        "- Create branches and write focused commits.\n"
        "- Resolve conflicts while preserving both sets of changes.\n"
        "- Review a pull request and explain how to verify it.",
        3,
        "beginner",
        True,
    ),
]

STUDENTS = [
    ("artem", "Artem"),
    ("ilya", "Ilya"),
    ("yaroslav", "Yaroslav"),
    ("dilshat", "Dilshat"),
    ("aliya", "Aliya"),
    ("ruslan", "Ruslan"),
    ("dana", "Dana"),
    ("timur", "Timur"),
]

DEMO_ENROLLMENTS = {
    "artem": "advanced-web-technology",
    "ilya": "full-stack-development",
}


def demo_password(email: str) -> str:
    return email.split("@", 1)[0]


def ensure_user(db, email, password, role, student_id=None):
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        return
    statement = (
        insert(User)
        .values(
            email=email,
            role=role,
            student_id=student_id,
            password_hash=password_hash.hash(password),
        )
        .on_conflict_do_nothing(index_elements=["email"])
    )
    db.execute(statement)


DEMO_LESSONS = {
    "advanced-web-technology": [
        (
            "Tracing a page request",
            "Follow a course request from a server component through FastAPI to PostgreSQL.",
        ),
        (
            "Querying the catalog",
            "Select course fields with GraphQL and compare the response with the REST catalog.",
        ),
        (
            "Updating live counters",
            "Follow an enrollment event from a committed transaction to two browser tabs.",
        ),
    ],
    "full-stack-development": [
        (
            "Designing a data model",
            "Model courses and students using a join table with a unique key.",
        ),
        (
            "Building the enrollment form",
            "Validate the form, post a request, and handle duplicate enrollment.",
        ),
        (
            "Deploying three services",
            "Connect the web, API, and database containers with health checks.",
        ),
    ],
    "advanced-database-theory": [
        (
            "Reading a query plan",
            "Use EXPLAIN to locate a sequential scan and estimate its cost.",
        ),
        (
            "Choosing indexes",
            "Compare composite indexes for filtering courses and sorting results.",
        ),
        (
            "Concurrent transactions",
            "Observe how row locks protect a record during concurrent edits.",
        ),
    ],
}


def seed_development(db, created_files: list[str]):
    marker = (
        insert(DemoSeed)
        .values(name="video-catalog-v1")
        .on_conflict_do_nothing()
        .returning(DemoSeed.name)
    )
    if db.scalar(marker) is None:
        return
    fields = ("id", "title", "description", "credits", "level", "is_elective")
    db.execute(
        insert(Course)
        .values([dict(zip(fields, row)) for row in COURSES])
        .on_conflict_do_nothing()
    )
    sample = Path(__file__).parent / "seed" / "sample.mp4"
    first_lesson = None
    for course_id, lessons in DEMO_LESSONS.items():
        existing = set(
            db.scalars(select(Lesson.title).where(Lesson.course_id == course_id))
        )
        last = (
            db.scalar(
                select(Lesson.position)
                .where(Lesson.course_id == course_id)
                .order_by(Lesson.position.desc())
                .limit(1)
            )
            or 0
        )
        for number, (title, description) in enumerate(lessons, 1):
            if title in existing:
                continue
            key = f"{uuid4().hex}.mp4"
            created_files.append(key)
            copyfile(sample, video_path(key))
            lesson = Lesson(
                course_id=course_id,
                position=last + number,
                title=title,
                description=description,
                duration_seconds=8,
                is_preview=number == 1,
                video_key=key,
                video_type="mp4",
                video_size=sample.stat().st_size,
            )
            db.add(lesson)
            if number == 1 and course_id == DEMO_ENROLLMENTS["artem"]:
                first_lesson = lesson
    db.flush()
    for index, (address, name) in enumerate(STUDENTS):
        email = f"{address}@example.test"
        student = db.scalar(select(Student).where(Student.email == email))
        if student is None:
            student = Student(email=email, name=name)
            db.add(student)
            db.flush()
        if index < 4:
            ensure_user(db, email, demo_password(email), "student", student.id)
        if course_id := DEMO_ENROLLMENTS.get(address):
            db.execute(
                insert(Enrollment)
                .values(student_id=student.id, course_id=course_id)
                .on_conflict_do_nothing()
            )
        if address == "artem" and first_lesson is not None:
            db.add(LessonProgress(student_id=student.id, lesson_id=first_lesson.id))
    email = "admin@example.test"
    ensure_user(db, email, demo_password(email), "admin")


def seed_production(db):
    local_ids = [f"{address}@example.test" for address, _ in STUDENTS[:4]] + [
        "admin@example.test"
    ]
    local_accounts = db.scalars(select(User).where(User.email.in_(local_ids)))
    if any(
        password_hash.verify(demo_password(user.email), user.password_hash)
        or password_hash.verify(user.email + "#local-demo", user.password_hash)
        for user in local_accounts
    ):
        raise SystemExit(
            "Use a separate PostgreSQL database without demo accounts for production"
        )
    if db.scalar(select(User.id).where(User.role == "admin").limit(1)) is not None:
        return
    settings = get_settings()
    try:
        data = Registration(
            email=settings.admin_email, name="Admin", password=settings.admin_password
        )
    except ValueError:
        raise SystemExit(
            "Set a valid ADMIN_EMAIL and ADMIN_PASSWORD (15–128 characters)"
        ) from None
    ensure_user(db, data.email, data.password.get_secret_value(), "admin")


if __name__ == "__main__":
    created_files: list[str] = []
    try:
        with SessionLocal.begin() as db:
            if get_settings().production:
                seed_production(db)
            else:
                seed_development(db, created_files)
    except BaseException:
        for key in created_files:
            remove_video(key)
        raise
