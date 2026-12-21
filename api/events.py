"""In-process fan-out. All client registry access happens on the ASGI loop."""

import asyncio
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, WebSocket

Message = dict[str, Any]
clients: dict[WebSocket, tuple[int, asyncio.Queue[Message]]] = {}
_loop: asyncio.AbstractEventLoop | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _loop
    _loop = asyncio.get_running_loop()
    try:
        yield
    finally:
        clients.clear()
        _loop = None


def publish(event: str, course_id: str, **counts: int) -> None:
    """Called after commit from either a REST worker or a GraphQL resolver."""
    message = {"type": event, "courseId": course_id, **counts}

    def broadcast():
        for socket, (_, queue) in tuple(clients.items()):
            if queue.full():
                clients.pop(socket, None)
                asyncio.create_task(socket.close(code=1013))
            else:
                queue.put_nowait(message)

    if _loop is not None:
        _loop.call_soon_threadsafe(broadcast)
