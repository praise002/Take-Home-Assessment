from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.dependencies import get_current_user, require_roles
from src.auth.enums import UserRole
from src.db.database import get_session
from src.db.models import User
from src.leave_requests import schema_examples as docs
from src.leave_requests.dependencies import get_leave_request_service
from src.leave_requests.schemas import (
    LeaveRequestCreate,
    LeaveRequestCreatedResponse,
    LeaveRequestDetailResponse,
    LeaveRequestListResponse,
    LeaveRequestStatusUpdateResponse,
    StatusUpdate,
)
from src.leave_requests.service import LeaveRequestService

router = APIRouter()


@router.post(
    "",
    response_model=LeaveRequestCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    responses=docs.CREATE_RESPONSES,
    summary="Submit a leave request",
    description=(
        "Employees submit a new leave request. `employee_id` is taken from the "
        "authenticated user's JWT — it is never read from the request body, so "
        "an employee cannot submit leave on someone else's behalf.\n\n"
        "The request starts in `pending` status with no `approval_message`, "
        "`message_source`, or `reviewed_by`.\n\n"
        "**Requires:** `employee` role."
    ),
)
async def create_leave_request(
    data: LeaveRequestCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
    service: Annotated[LeaveRequestService, Depends(get_leave_request_service)],
    _: Annotated[bool, require_roles(UserRole.employee)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> LeaveRequestCreatedResponse:
    return await service.create(data, current_user, session)


@router.get(
    "",
    response_model=LeaveRequestListResponse,
    responses=docs.LIST_RESPONSES,
    summary="List leave requests",
    description=(
        "Returns leave requests scoped by the caller's role:\n"
        "- **employee** — only their own requests\n"
        "- **manager** — all requests across every employee\n\n"
        "Results are ordered by `created_at` descending (newest first).\n\n"
        "**Requires:** any authenticated user."
    ),
)
async def list_leave_requests(
    session: Annotated[AsyncSession, Depends(get_session)],
    service: Annotated[LeaveRequestService, Depends(get_leave_request_service)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> LeaveRequestListResponse:
    return await service.list(current_user, session)


@router.get(
    "/{request_id}",
    response_model=LeaveRequestDetailResponse,
    responses=docs.GET_RESPONSES,
    summary="Get a single leave request",
    description=(
        "Returns the details of one leave request by id.\n\n"
        "Any authenticated user may call this endpoint, but the result is "
        "role-scoped: an employee only receives their own requests, while a "
        "manager can fetch any request. If the request does not exist **or** "
        "the caller is not allowed to see it, the endpoint returns `404` — "
        "it never leaks whether a request exists that the caller cannot "
        "access.\n\n"
        "**Requires:** any authenticated user."
    ),
)
async def get_leave_request(
    request_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
    service: Annotated[LeaveRequestService, Depends(get_leave_request_service)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> LeaveRequestDetailResponse:
    return await service.get(request_id, current_user, session)


@router.patch(
    "/{request_id}/status",
    response_model=LeaveRequestStatusUpdateResponse,
    responses=docs.UPDATE_STATUS_RESPONSES,
    summary="Approve or reject a leave request",
    description=(
        "A manager approves or rejects a pending leave request by sending "
        '`{"status": "approved"}` or `{"status": "rejected"}`.\n\n'
        "On approval, the API calls an OpenAI-compatible provider to "
        "generate a short, friendly approval message. If that call fails "
        "(timeout, rate limit, provider down), it falls back to a "
        "deterministic template and records `message_source: template` so "
        "AI-written and fallback messages are distinguishable. The status "
        "change itself never fails because of the AI.\n\n"
        "On rejection, no AI call is made — `approval_message` and "
        "`message_source` stay null.\n\n"
        "A request that is already approved or rejected cannot be reviewed "
        "again (returns 409).\n\n"
        "Requires: manager role."
    ),
)
async def update_leave_request_status(
    request_id: int,
    data: StatusUpdate,
    session: Annotated[AsyncSession, Depends(get_session)],
    service: Annotated[LeaveRequestService, Depends(get_leave_request_service)],
    _: Annotated[bool, require_roles(UserRole.manager)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> LeaveRequestStatusUpdateResponse:
    return await service.update_status(request_id, data, current_user, session)
