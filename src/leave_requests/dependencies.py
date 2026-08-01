from typing import Annotated

from fastapi import Depends

from src.leave_requests.repository import LeaveRequestRepository
from src.leave_requests.service import LeaveRequestService


def get_leave_request_repo() -> LeaveRequestRepository:
    return LeaveRequestRepository()


def get_leave_request_service(
    repo: Annotated[LeaveRequestRepository, Depends(get_leave_request_repo)],
) -> LeaveRequestService:
    return LeaveRequestService(repo=repo)
