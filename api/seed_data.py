from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from db import SessionLocal
from models import Course, Enrollment, Student, User
from schemas import Registration
from services import password_hash
from settings import get_settings

COURSES = [
    ("modern-frontend", "Modern Frontend: React and Next.js", "Explore React 19, Server Components, and the App Router.", 5, "intermediate", False, 24),
    ("backend-fastapi", "Backend Foundations: FastAPI", "Build REST APIs in Python with FastAPI and Pydantic.", 5, "intermediate", False, 19),
    ("databases-postgresql", "Relational Databases: PostgreSQL", "Design data schemas and work with SQLAlchemy and Alembic migrations.", 5, "intermediate", False, 15),
    ("api-design", "API Design: REST and GraphQL", "Compare two API styles in one practical project.", 4, "beginner", True, 11),
    ("web-security", "Web Security Essentials", "Learn about sessions, access control, and protecting web applications.", 4, "intermediate", False, 21),
    ("ai-integration", "AI Integration in Applications", "Build recommendations and catalog search with the OpenAI API.", 5, "beginner", True, 32),
    ("web-foundations", "Web Development Foundations", "Create your first page with HTML and CSS. Learn semantics, responsive layouts, and accessibility.", 5, "beginner", False, 32),
    ("python-practice", "Practical Python", "Write small Python programs, use collections, and learn to interpret errors.", 5, "beginner", False, 28),
    ("interface-design", "Interface Design", "Design an interface from initial research to an interactive prototype.", 3, "beginner", True, 24),
    ("typescript", "Advanced TypeScript", "Model state with conditional types and generics, define module contracts, and test them at the type level.", 4, "advanced", False, 18),
    ("docker", "Docker and Compose", "Containerize a web application, configure networking, and persist data in volumes.", 3, "intermediate", True, 14),
    ("git", "Teamwork with Git", "Manage project history, resolve conflicts, and review pull requests.", 3, "beginner", True, 12),
]

STUDENTS = [
    ("artem", "Artem"), ("ilya", "Ilya"), ("yaroslav", "Yaroslav"), ("dilshat", "Dilshat"),
    ("aliya", "Aliya"), ("ruslan", "Ruslan"), ("dana", "Dana"), ("timur", "Timur"),
]

def demo_password(email):
    return email + "#local-demo"


def ensure_user(db, email, password, role, student_id=None):
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        return
    statement = insert(User).values(
        email=email, role=role, student_id=student_id, password_hash=password_hash.hash(password),
    ).on_conflict_do_nothing(index_elements=["email"])
    db.execute(statement)


def seed_development(db):
    course_fields = ("id", "title", "description", "credits", "level", "is_elective", "likes")
    if db.scalar(select(Course.id).limit(1)) is not None:
        return
    if db.scalar(select(Student.id).limit(1)) is not None or db.scalar(select(User.id).limit(1)) is not None:
        return
    db.execute(insert(Course).values([dict(zip(course_fields, row)) for row in COURSES]))
    for index, (address, name) in enumerate(STUDENTS):
        email = f"{address}@example.test"
        student = Student(email=email, name=name)
        db.add(student)
        db.flush()
        if index < 4:
            ensure_user(db, email, demo_password(email), "student", student.id)
        if index < 2:
            db.add(Enrollment(student_id=student.id, course_id=COURSES[index][0]))
    email = "admin@example.test"
    ensure_user(db, email, demo_password(email), "admin")


def seed_production(db):
    local_ids = [f"{address}@example.test" for address, _ in STUDENTS[:4]] + ["admin@example.test"]
    local_accounts = db.scalars(select(User).where(User.email.in_(local_ids)))
    if any(password_hash.verify(demo_password(user.email), user.password_hash) for user in local_accounts):
        raise SystemExit("Use a separate PostgreSQL database without demo accounts for production")
    if db.scalar(select(User.id).where(User.role == "admin").limit(1)) is not None:
        return
    settings = get_settings()
    try:
        data = Registration(email=settings.admin_email, name="Admin", password=settings.admin_password)
    except ValueError:
        raise SystemExit("Set a valid ADMIN_EMAIL and ADMIN_PASSWORD (15–128 characters)") from None
    ensure_user(db, data.email, data.password.get_secret_value(), "admin")


if __name__ == "__main__":
    with SessionLocal.begin() as db:
        if get_settings().production:
            seed_production(db)
        else:
            seed_development(db)
