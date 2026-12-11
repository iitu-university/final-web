import logging
from pathlib import Path

from config import settings

logger = logging.getLogger("uvicorn.error")


def video_path(key: str) -> Path:
    return Path(settings.video_dir) / key


def remove_video(key: str | None) -> None:
    if key is None:
        return
    try:
        video_path(key).unlink(missing_ok=True)
    except OSError as error:
        logger.error("Could not remove a lesson video (%s)", type(error).__name__)
