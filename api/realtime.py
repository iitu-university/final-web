"""RT-01–03: single-use socket tickets and a read-only course event channel."""

import asyncio
import json
import secrets
from time import monotonic

from fastapi import APIRouter, Response, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from auth import CurrentUser
from config import settings
from events import clients
from problem import documentation

router = APIRouter(tags=["Real-Time"])
tickets: dict[str, tuple[int, float]] = {}


class Ticket(BaseModel):
    ticket: str


@router.post(
    "/ws/ticket",
    response_model=Ticket,
    summary="Issue a one-use WebSocket ticket",
    responses=documentation(401, 503),
)
async def issue_ticket(user: CurrentUser, response: Response):
    now = monotonic()
    for token, (_, expiry) in tuple(tickets.items()):
        if expiry <= now:
            del tickets[token]
    value = secrets.token_urlsafe(32)
    tickets[value] = (user.id, now + 30)
    response.headers["Cache-Control"] = "no-store"
    return Ticket(ticket=value)


async def receive(socket: WebSocket, queue: asyncio.Queue) -> None:
    while True:
        message = await socket.receive()
        if message["type"] == "websocket.disconnect":
            return
        text = message.get("text")
        if text is not None and len(text.encode()) <= 1024:
            try:
                if json.loads(text) == {"type": "ping"}:
                    await queue.put({"type": "pong"})
                    continue
            except ValueError:
                pass
        await socket.close(code=1008)
        return


async def send(socket: WebSocket, queue: asyncio.Queue) -> None:
    while True:
        event = await queue.get()
        await asyncio.wait_for(socket.send_json(event), timeout=2)


@router.websocket("/ws")
async def connect(socket: WebSocket):
    ticket = socket.query_params.get("ticket", "")
    if socket.headers.get("origin") != settings.frontend_origin:
        await socket.close(code=4401)
        return
    identity = tickets.pop(ticket, None)
    if identity is None or identity[1] <= monotonic():
        await socket.close(code=4401)
        return
    user_id = identity[0]
    if sum(uid == user_id for uid, _ in clients.values()) >= 5:
        await socket.accept()
        await socket.close(code=4429)
        return

    queue = asyncio.Queue(maxsize=64)
    clients[socket] = (user_id, queue)
    tasks = []
    try:
        await socket.accept()
        tasks = [
            asyncio.create_task(receive(socket, queue)),
            asyncio.create_task(send(socket, queue)),
        ]
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except TimeoutError:
        await socket.close(code=1013)
    except (WebSocketDisconnect, RuntimeError, OSError):
        pass
    finally:
        clients.pop(socket, None)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
