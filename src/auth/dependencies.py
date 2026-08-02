from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.bearer import AccessTokenBearer, get_redis
from src.auth.enums import UserRole
from src.auth.errors import (
    InvalidToken,
    NotAuthenticated,
    RefreshTokenRequired,
    UserNotActive,
)
from src.auth.models import User
from src.auth.redis import RedisService
from src.auth.repository import UserRepository
from src.auth.security import decode_token
from src.auth.service import AuthService
from src.core.errors import InsufficientPermission
from src.db.database import get_session


def get_user_repo() -> UserRepository:
    return UserRepository()


def get_auth_service(
    redis: Annotated[RedisService, Depends(get_redis)],
    user_repo: Annotated[UserRepository, Depends(get_user_repo)],
) -> AuthService:
    return AuthService(
        user_repo=user_repo,
        redis=redis,
    )


_http_bearer = HTTPBearer(auto_error=False, scheme_name="RefreshTokenBearer")


async def get_refresh_token_data(
    request: Request,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_http_bearer)],
    session: Annotated[AsyncSession, Depends(get_session)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> dict:
    """Validates a refresh token and checks its JTI against the Redis
    allowlist. Use on refresh and logout endpoints."""
    creds = await _http_bearer(request)
    if creds is None:
        raise NotAuthenticated()

    token_data = decode_token(creds.credentials)
    if not token_data:
        raise InvalidToken()
    if token_data.get("token_type") != "refresh":
        raise RefreshTokenRequired()

    user_id = token_data.get("user", {}).get("user_id")
    jti = token_data.get("jti")
    if not user_id or not jti:
        raise InvalidToken()

    if not await auth_service.is_refresh_token_valid(user_id, jti, session):
        raise InvalidToken()

    return token_data


async def get_current_user(
    token_data: Annotated[dict, Depends(AccessTokenBearer())],
    session: Annotated[AsyncSession, Depends(get_session)],
    auth_service: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    """Resolves the authenticated User from an access token. Raises typed
    errors for inactive accounts."""
    user_uuid = token_data["user"]["user_id"]
    user = await auth_service.get_user_by_uuid(user_uuid, session)

    if user is None:
        raise NotAuthenticated()
    if not user.is_active:
        raise UserNotActive()

    return user


class RoleChecker:
    """Dependency guard enforcing role-based access control."""

    def __init__(self, allowed_roles: list[UserRole]) -> None:
        self.allowed_roles = allowed_roles

    def __call__(
        self, current_user: Annotated[User, Depends(get_current_user)]
    ) -> bool:
        if current_user.role in self.allowed_roles:
            return True
        raise InsufficientPermission()


def require_roles(*roles: UserRole):
    """Shorthand dependency for role-based access control."""

    async def dep(_: Annotated[bool, Depends(RoleChecker(list(roles)))]):
        pass

    return Depends(dep)
