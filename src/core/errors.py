from collections.abc import Awaitable, Callable

from fastapi import FastAPI, status
from fastapi.exceptions import RequestValidationError
from fastapi.requests import Request
from fastapi.responses import JSONResponse

from src.core.custom_logging import get_logger
from src.core.exceptions import (
    InsufficientPermission,
    NotFound,
    UnprocessableEntity,
)

log = get_logger(__name__)


def register_global_error_handlers(app: FastAPI):
    app.add_exception_handler(
        NotFound, create_exception_handler(status.HTTP_404_NOT_FOUND)
    )
    app.add_exception_handler(
        InsufficientPermission, create_exception_handler(status.HTTP_403_FORBIDDEN)
    )
    app.add_exception_handler(
        UnprocessableEntity,
        create_exception_handler(status.HTTP_422_UNPROCESSABLE_CONTENT),
    )

    app.add_exception_handler(RequestValidationError, validation_exception_handler)  # type: ignore
    app.add_exception_handler(Exception, internal_server_error_handler)


def validation_exception_handler(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    raw_errors = exc.errors()
    modified_details = [
        {"field": error["loc"][-1], "message": error["msg"]} for error in raw_errors
    ]

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "status": "error",
            "message": "Validation error",
            "errors": modified_details,
        },
    )


def internal_server_error_handler(request, exc: Exception):

    log.error("unhandled_exception", error=str(exc), exc_info=exc)

    return JSONResponse(
        status_code=500,
        content={
            "status": "failure",
            "message": "Internal server error",
            "err_code": "internal_server_error",
        },
    )


def create_exception_handler(
    status_code: int,
) -> Callable[[Request, Exception], Awaitable[JSONResponse]]:
    async def exception_handler(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status_code,
            content={
                "status": "failure",
                "message": getattr(exc, "message", str(exc)),
                "err_code": getattr(exc, "error_code", "unknown_error"),
            },
        )

    return exception_handler
