from fastapi import FastAPI, status

from src.auth.exceptions import (
    AccessTokenRequired,
    InvalidCredentials,
    InvalidToken,
    NotAuthenticated,
    RefreshTokenRequired,
    UserAlreadyExists,
    UserNotActive,
)
from src.core.errors import create_exception_handler


def register_auth_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(
        NotAuthenticated, create_exception_handler(status.HTTP_401_UNAUTHORIZED)
    )
    app.add_exception_handler(
        InvalidToken, create_exception_handler(status.HTTP_401_UNAUTHORIZED)
    )
    app.add_exception_handler(
        AccessTokenRequired, create_exception_handler(status.HTTP_401_UNAUTHORIZED)
    )
    app.add_exception_handler(
        RefreshTokenRequired, create_exception_handler(status.HTTP_401_UNAUTHORIZED)
    )
    app.add_exception_handler(
        InvalidCredentials, create_exception_handler(status.HTTP_401_UNAUTHORIZED)
    )
    app.add_exception_handler(
        UserAlreadyExists, create_exception_handler(status.HTTP_409_CONFLICT)
    )
    app.add_exception_handler(
        UserNotActive, create_exception_handler(status.HTTP_403_FORBIDDEN)
    )
