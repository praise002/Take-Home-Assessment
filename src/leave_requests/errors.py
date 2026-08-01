from fastapi import FastAPI, status

from src.core.errors import create_exception_handler
from src.leave_requests.exceptions import (
    LeaveRequestAlreadyReviewed,
    LeaveRequestNotFound,
)


def register_leave_request_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(
        LeaveRequestNotFound, create_exception_handler(status.HTTP_404_NOT_FOUND)
    )
    app.add_exception_handler(
        LeaveRequestAlreadyReviewed,
        create_exception_handler(status.HTTP_409_CONFLICT),
    )
