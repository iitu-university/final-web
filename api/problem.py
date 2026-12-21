from collections.abc import Mapping
from datetime import UTC, datetime
from http import HTTPStatus
import logging
import sys
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException

from schemas import (
    REGISTRATION_PASSWORD_MAX_LENGTH,
    REGISTRATION_PASSWORD_MIN_LENGTH,
    ProblemView,
)
from services import ServiceError

logger = logging.getLogger("catalog.security")
logger.setLevel(logging.INFO)
logger.propagate = False
logger.addHandler(logging.StreamHandler(sys.stdout))

# Uvicorn's websocket handshakes are logged independently of --no-access-log.
logging.getLogger("uvicorn.error").addFilter(
    lambda record: "ticket=" not in record.getMessage()
)


class Problem(Exception):
    status: int
    code: str
    detail: str
    errors: list[dict[str, str]] | None
    headers: Mapping[str, str]

    def __init__(
        self,
        status: int,
        code: str,
        detail: str,
        *,
        errors: list[dict[str, str]] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(detail)
        self.status = status
        self.code = code
        self.detail = detail
        self.errors = errors
        self.headers = headers or {}


def json_problem(problem: Problem) -> JSONResponse:
    payload: dict[str, object] = {
        "type": f"https://example.com/problems/{problem.code}",
        "title": HTTPStatus(problem.status).phrase,
        "status": problem.status,
        "detail": problem.detail,
    }
    if problem.errors is not None:
        payload["errors"] = problem.errors
    return JSONResponse(
        payload,
        status_code=problem.status,
        headers=problem.headers,
        media_type="application/problem+json",
    )


class ProblemDetailsAPI(FastAPI):
    def openapi(self) -> dict[str, Any]:
        document = super().openapi()
        schemas = document.setdefault("components", {}).setdefault("schemas", {})
        if "ProblemView" not in schemas:
            problem_schema = ProblemView.model_json_schema(
                ref_template="#/components/schemas/{model}"
            )
            schemas.update(problem_schema.pop("$defs", {}))
            schemas["ProblemView"] = problem_schema
        return document


def documentation(*codes: int) -> dict[int | str, dict[str, Any]]:
    return {
        code: {
            "description": HTTPStatus(code).phrase,
            "content": {
                "application/problem+json": {
                    "schema": {"$ref": "#/components/schemas/ProblemView"}
                },
            },
        }
        for code in codes
    }


async def handle_problem(request: Request, problem: Problem) -> JSONResponse:
    if problem.status in (401, 403, 429):
        principal = getattr(request.state, "principal", "anonymous")
        logger.warning(
            "%s access denied status=%s code=%s principal=%r",
            datetime.now(UTC).isoformat(),
            problem.status,
            problem.code,
            principal,
        )
    return json_problem(problem)


async def handle_validation(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    issues: list[dict[str, str]] = []
    for issue in error.errors():
        parts = issue["loc"][1:]
        field = ".".join(map(str, parts)) or "body"
        message = str(issue["msg"])
        if field == "password" and issue["type"] != "missing":
            message = (
                f"Password must contain {REGISTRATION_PASSWORD_MIN_LENGTH} "
                f"to {REGISTRATION_PASSWORD_MAX_LENGTH} characters"
            )
        issues.append({"field": field, "message": message})
    return json_problem(
        Problem(
            422, "validation-error", "Check the information you entered", errors=issues
        )
    )


async def handle_http(request: Request, error: HTTPException) -> JSONResponse:
    codes = {404: "not-found", 405: "method-not-allowed"}
    detail = (
        error.detail
        if isinstance(error.detail, str)
        else HTTPStatus(error.status_code).phrase
    )
    return json_problem(
        Problem(
            error.status_code,
            codes.get(error.status_code, "http-error"),
            detail,
            headers=error.headers,
        )
    )


async def handle_database_error(
    request: Request, error: OperationalError
) -> JSONResponse:
    logger.error("database temporarily unavailable")
    return json_problem(
        Problem(503, "database-unavailable", "The database is temporarily unavailable")
    )


async def handle_unexpected_error(request: Request, error: Exception) -> JSONResponse:
    logger.error("unhandled request error kind=%s", type(error).__name__)
    return json_problem(Problem(500, "internal-error", "Internal server error"))


SERVICE_STATUS = {
    "authentication-required": 401,
    "invalid-credentials": 401,
    "forbidden": 403,
    "course-not-found": 404,
    "lesson-not-found": 404,
    "video-not-found": 404,
    "video-too-large": 413,
    "unsupported-video-type": 415,
    "student-not-found": 404,
    "enrollment-not-found": 404,
    "already-enrolled": 409,
    "course-id-taken": 409,
    "course-has-enrollments": 409,
    "email-taken": 409,
    "rate-limited": 429,
    "ai-bad-response": 502,
    "ai-unavailable": 503,
}


async def handle_service_error(request: Request, error: ServiceError) -> JSONResponse:
    status = SERVICE_STATUS[error.code]
    headers: dict[str, str] = {}
    if status == 401:
        headers["WWW-Authenticate"] = "Bearer"
    if error.retry_after is not None:
        headers["Retry-After"] = str(error.retry_after)
    return await handle_problem(
        request, Problem(status, error.code, error.message, headers=headers)
    )
