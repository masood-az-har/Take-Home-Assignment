from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from typing import Annotated, Literal

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db import DBSession
from app.models import User

router = APIRouter(prefix="/api/auth", tags=["Auth"])
bearer = HTTPBearer(auto_error=False)
passwords = PasswordHash.recommended()
dummy_hash = passwords.hash(token_urlsafe(32))
TOKEN_ISSUER = "doorlight"
TOKEN_AUDIENCE = "doorlight-api"


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: Annotated[str, Field(min_length=1, max_length=128)]


class Registration(Login):
    password: Annotated[str, Field(min_length=8, max_length=128)]


class Account(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    is_admin: bool


class AuthResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: Account


def unauthorized(message: str = "Sign in with a valid access token.") -> HTTPException:
    return HTTPException(401, message, headers={"WWW-Authenticate": "Bearer"})


def issue_token(user: User, request: Request) -> AuthResponse:
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(user.id),
            "iat": now,
            "exp": now + timedelta(hours=2),
            "iss": TOKEN_ISSUER,
            "aud": TOKEN_AUDIENCE,
        },
        request.app.state.settings.jwt_secret.get_secret_value(),
        algorithm="HS256",
    )
    return AuthResponse(access_token=token, user=Account.model_validate(user))


def get_current_user(
    request: Request,
    db: DBSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None:
        raise unauthorized()
    try:
        claims = jwt.decode(
            credentials.credentials,
            request.app.state.settings.jwt_secret.get_secret_value(),
            algorithms=["HS256"],
            issuer=TOKEN_ISSUER,
            audience=TOKEN_AUDIENCE,
            options={"require": ["sub", "iat", "exp"]},
        )
        user_id = int(claims["sub"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise unauthorized() from exc

    user = db.get(User, user_id)
    if user is None:
        raise unauthorized()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Administrator access is required.")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


@router.post("/register", status_code=201)
def register(payload: Registration, db: DBSession, request: Request) -> AuthResponse:
    user = User(email=payload.email.lower(), password_hash=passwords.hash(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if exc.orig.args[0] != 1062:
            raise
        raise HTTPException(409, "An account already exists for this email.") from exc
    return issue_token(user, request)


@router.post("/login")
def login(payload: Login, db: DBSession, request: Request) -> AuthResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    valid = passwords.verify(payload.password, user.password_hash if user else dummy_hash)
    if user is None or not valid:
        raise unauthorized("Invalid email or password.")
    return issue_token(user, request)
