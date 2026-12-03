from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from db import SessionLocal
from models import Course, Enrollment, Student, User
from schemas import Registration
from services import password_hash
from settings import get_settings

COURSES = [
    ("modern-frontend", "Современный фронтенд: React и Next.js", "React 19, серверные компоненты и App Router.", 5, "intermediate", False, 24),
    ("backend-fastapi", "Основы бэкенда: FastAPI", "REST API на Python с FastAPI и Pydantic.", 5, "intermediate", False, 19),
    ("databases-postgresql", "Реляционные базы данных: PostgreSQL", "Схема данных, SQLAlchemy и миграции Alembic.", 5, "intermediate", False, 15),
    ("api-design", "Проектирование API: REST и GraphQL", "Сравните два подхода в одном проекте.", 4, "beginner", True, 11),
    ("web-security", "Основы веб-безопасности", "Как работают сессии, контроль доступа и защита веб-приложений.", 4, "intermediate", False, 21),
    ("ai-integration", "Интеграция AI в приложения", "Рекомендации и поиск по каталогу с OpenAI API.", 5, "beginner", True, 32),
    ("web-foundations", "Веб с нуля", "Создайте свою первую веб-страницу на HTML и CSS. Разберитесь в семантике, адаптивной вёрстке и доступности.", 5, "beginner", False, 32),
    ("python-practice", "Python на практике", "Пишите небольшие программы на Python, работайте с коллекциями и научитесь читать ошибки.", 5, "beginner", False, 28),
    ("interface-design", "Дизайн интерфейсов", "Спроектируйте интерфейс от исследования задачи до интерактивного прототипа.", 3, "beginner", True, 24),
    ("typescript", "Продвинутый TypeScript", "Моделируйте состояние условными типами и обобщениями, описывайте контракты модулей и тестируйте их на уровне типов.", 4, "advanced", False, 18),
    ("docker", "Docker и Compose", "Контейнеризируйте веб-приложение, настройте сеть и научитесь сохранять данные в томах.", 3, "intermediate", True, 14),
    ("git", "Командная работа с Git", "Ведите историю проекта, разрешайте конфликты и проводите ревью pull request.", 3, "beginner", True, 12),
]

STUDENTS = [
    ("aigerim", "Айгерим Садыкова"), ("daniyar", "Данияр Беков"), ("asel", "Асель Омарова"), ("ilia", "Илья"),
    ("aliya", "Алия"), ("ruslan", "Руслан"), ("dana", "Дана"), ("timur", "Тимур"),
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
        if index < 3:
            ensure_user(db, email, demo_password(email), "student", student.id)
        if index < 2:
            db.add(Enrollment(student_id=student.id, course_id=COURSES[index][0]))
    email = "admin@example.test"
    ensure_user(db, email, demo_password(email), "admin")


def seed_production(db):
    local_ids = [f"{address}@example.test" for address, _ in STUDENTS[:3]] + ["admin@example.test"]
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
