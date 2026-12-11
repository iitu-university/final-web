import os
import secrets
import subprocess
import sys
from pathlib import Path


def configure_local_environment():
    if os.getenv("ENV") != "development" or os.getenv("LOCAL_BOOTSTRAP") != "true":
        return
    if not os.getenv("SECRET_KEY"):
        os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
    if not os.getenv("DATABASE_URL"):
        password = Path("/run/catalog-local/db-password")
        if not password.is_file():
            raise SystemExit("Set DATABASE_URL when using a custom PostgreSQL password")
        value = password.read_text().strip()
        os.environ["DATABASE_URL"] = (
            f"postgresql+psycopg://catalog:{value}@db:5432/catalog"
        )


if __name__ == "__main__":
    configure_local_environment()
    if len(sys.argv) > 1:
        os.execvp(sys.argv[1], sys.argv[1:])
    subprocess.run(["alembic", "upgrade", "head"], check=True)
    subprocess.run(["python", "-m", "seed_data"], check=True)
    os.execvp(
        "uvicorn",
        [
            "uvicorn",
            "main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
            "--no-access-log",
        ],
    )
