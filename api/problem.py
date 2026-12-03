from datetime import UTC, datetime
from http import HTTPStatus
import logging

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

from schemas import ProblemView

logger = logging.getLogger("uvicorn.error")


class Problem(Exception):
    def __init__(self, status, code, detail, *, errors=None, headers=None):
        super().__init__(detail)
        self.status = status
        self.code = code
        self.detail = detail
        self.errors = errors
        self.headers = headers or {}


def json_problem(problem):
    payload = {
        "type": f"https://example.com/problems/{problem.code}",
        "title": HTTPStatus(problem.status).phrase,
        "status": problem.status,
        "detail": problem.detail,
    }
    if problem.errors is not None:
        payload["errors"] = problem.errors
    return JSONResponse(
        payload, status_code=problem.status, headers=problem.headers,
        media_type="application/problem+json",
    )


def documentation(*codes):
    return {
        code: {
            "description": HTTPStatus(code).phrase,
            "content": {
                "application/problem+json": {"schema": ProblemView.model_json_schema()},
            },
        }
        for code in codes
    }


async def handle_problem(request: Request, problem: Problem):
    if problem.status in (401, 403, 429):
        principal = getattr(request.state, "principal", "anonymous")
        logger.warning(
            "%s access denied status=%s code=%s principal=%r",
            datetime.now(UTC).isoformat(), problem.status, problem.code, principal,
        )
    return json_problem(problem)


async def handle_validation(request: Request, error: RequestValidationError):
    issues = []
    for issue in error.errors():
        parts = issue["loc"][1:]
        field = ".".join(map(str, parts)) or "body"
        message = issue["msg"]
        if field == "password" and issue["type"] != "missing":
            message = "Пароль должен содержать от 15 до 128 символов"
        issues.append({"field": field, "message": message})
    return json_problem(Problem(422, "validation-error", "Проверьте введённые данные", errors=issues))


async def handle_http(request: Request, error: HTTPException):
    codes = {404: "not-found", 405: "method-not-allowed"}
    detail = error.detail if isinstance(error.detail, str) else HTTPStatus(error.status_code).phrase
    return json_problem(Problem(
        error.status_code, codes.get(error.status_code, "http-error"), detail, headers=error.headers,
    ))


async def handle_database_error(request: Request, error: OperationalError):
    logger.error("database temporarily unavailable")
    return json_problem(Problem(503, "database-unavailable", "База данных временно недоступна"))


async def handle_unexpected_error(request: Request, error: Exception):
    logger.error("unhandled request error kind=%s", type(error).__name__)
    return json_problem(Problem(500, "internal-error", "Внутренняя ошибка сервера"))


SERVICE_STATUS = {
    "authentication-required": 401,
    "invalid-credentials": 401,
    "forbidden": 403,
    "course-not-found": 404,
    "student-not-found": 404,
    "enrollment-not-found": 404,
    "already-enrolled": 409,
    "course-id-taken": 409,
    "course-has-enrollments": 409,
    "email-taken": 409,
    "rate-limited": 429,
}


async def handle_service_error(request, error):
    status = SERVICE_STATUS[error.code]
    headers = {}
    if status == 401:
        headers["WWW-Authenticate"] = "Bearer"
    if error.retry_after is not None:
        headers["Retry-After"] = str(error.retry_after)
    return await handle_problem(request, Problem(status, error.code, error.message, headers=headers))
