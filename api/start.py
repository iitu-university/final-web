import os
import subprocess
import sys
from pathlib import Path


def configure_local_environment():
    if os.getenv("ENV") != "development" or os.getenv("LOCAL_BOOTSTRAP") != "true":
        return
    if not os.getenv("SECRET_KEY"):
        key = Path("/run/catalog-local/jwt-key")
        if not key.is_file():
            raise SystemExit("Set SECRET_KEY or start the development database first")
        os.environ["SECRET_KEY"] = key.read_text().strip()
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
    if os.getenv("AI_MODE", "mock") == "mock":
        subprocess.run(["python", "-m", "reindex"], check=True)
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
