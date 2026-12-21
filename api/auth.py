"""Login and authentication dependencies for REST and GraphQL."""

from typing import Annotated
from urllib.parse import parse_qs

import jwt
from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

import services
from config import settings
from db import get_db
from models import User
from problem import documentation
from schemas import AccessToken, Credentials, Registration
from security import create_access_token, read_access_token

SessionDep = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)
router = APIRouter(prefix="/auth", tags=["Authentication"])


def token_response(user, response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return AccessToken(
        access_token=create_access_token(user.id),
        expires_in=settings.access_token_minutes * 60,
    )


@router.post(
    "/register",
    status_code=201,
    response_model=AccessToken,
    summary="Register a student",
    responses=documentation(409, 422, 503),
)
def register(data: Registration, db: SessionDep, response: Response):
    user = services.register(
        db, data.email, data.name, data.password.get_secret_value()
    )
    return token_response(user, response)


async def read_credentials(request: Request) -> Credentials:
    content_type = request.headers.get("content-type", "").split(";", 1)[0]
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 8192:
            raise services.ServiceError(
                "invalid-credentials", "Incorrect email or password"
            )
        body.extend(chunk)
    try:
        if content_type == "application/x-www-form-urlencoded":
            form = parse_qs(body.decode(), max_num_fields=10)
            return Credentials(email=form["username"][0], password=form["password"][0])
        if content_type == "application/json":
            return Credentials.model_validate_json(bytes(body))
    except (ValidationError, ValueError, KeyError):
        pass
    raise services.ServiceError("invalid-credentials", "Incorrect email or password")


@router.post(
    "/login",
    response_model=AccessToken,
    summary="Create an authenticated session",
    responses=documentation(401, 429, 503),
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": Credentials.model_json_schema()},
                "application/x-www-form-urlencoded": {
                    "schema": {
                        "type": "object",
                        "required": ["username", "password"],
                        "properties": {
                            "username": {"type": "string"},
                            "password": {"type": "string", "format": "password"},
                        },
                    }
                },
            },
        }
    },
)
async def login(request: Request, db: SessionDep, response: Response):
    credentials = await read_credentials(request)
    request.state.principal = credentials.email[:254].strip().lower()
    user = await run_in_threadpool(
        services.login, db, credentials.email, credentials.password.get_secret_value()
    )
    return token_response(user, response)


def get_optional_user(
    authorization: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: SessionDep,
    request: Request,
) -> User | None:
    if authorization is None:
        return None
    try:
        user_id = read_access_token(authorization.credentials)
    except jwt.InvalidTokenError:
        return None
    user = db.get(User, user_id)
    if user is not None:
        request.state.principal = user.id
    return user


def get_current_user(user: Annotated[User | None, Depends(get_optional_user)]) -> User:
    return services.require_user(user)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    return services.require_admin(user)


AdminUser = Annotated[User, Depends(require_admin)]
