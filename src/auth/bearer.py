from typing import Any

from fastapi import Request
from fastapi.security import HTTPBearer

from src.auth.errors import AccessTokenRequired, InvalidToken, NotAuthenticated
from src.auth.redis import RedisService
from src.auth.security import decode_token


def get_redis(request: Request) -> RedisService:
    return request.app.state.redis


class TokenBearer(HTTPBearer):
    """Base class for JWT bearer extraction."""

    def __init__(self, auto_error: bool = False):
        super().__init__(auto_error=auto_error)

    async def __call__(self, request: Request) -> Any:
        creds = await super().__call__(request)
        if creds is None:
            raise NotAuthenticated()

        token_data = decode_token(creds.credentials)
        if token_data is None:
            raise InvalidToken()

        self.verify_token_data(token_data)
        return token_data

    def verify_token_data(self, token_data: dict) -> None:
        raise NotImplementedError("Subclasses must implement verify_token_data")


class AccessTokenBearer(TokenBearer):
    """Validates access tokens (stateless — no Redis lookup required).
    Use on any protected route."""

    def verify_token_data(self, token_data: dict) -> None:
        if token_data.get("token_type") != "access":
            raise AccessTokenRequired()
