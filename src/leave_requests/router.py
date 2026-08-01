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
    LeaveRequestResponse,
    StatusUpdate,
)
from src.leave_requests.service import LeaveRequestService

router = APIRouter()


@router.post(
    "",
    response_model=LeaveRequestResponse,
    status_code=status.HTTP_201_CREATED,
    responses=docs.CREATE_RESPONSES,
)
async def create_leave_request(
    data: LeaveRequestCreate,
    session: Annotated[AsyncSession, Depends(get_session)],
    service: Annotated[LeaveRequestService, Depends(get_leave_request_service)],
    _: Annotated[bool, require_roles(UserRole.employee)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> LeaveRequestResponse:
    return await service.create(data, current_user, session)


@router.get(
    "", response_model=list[LeaveRequestResponse], responses=docs.LIST_RESPONSES
)
async def list_leave_requests(
    session: Annotated[AsyncSession, Depends(get_session)],
    service: Annotated[LeaveRequestService, Depends(get_leave_request_service)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[LeaveRequestResponse]:
    return await service.list(current_user, session)


@router.get(
    "/{request_id}",
    response_model=LeaveRequestResponse,
    responses=docs.GET_RESPONSES,
)
async def get_leave_request(
    request_id: int,
    session: Annotated[AsyncSession, Depends(get_session)],
    service: Annotated[LeaveRequestService, Depends(get_leave_request_service)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> LeaveRequestResponse:
    return await service.get(request_id, current_user, session)


@router.patch(
    "/{request_id}/status",
    response_model=LeaveRequestResponse,
    responses=docs.UPDATE_STATUS_RESPONSES,
)
async def update_leave_request_status(
    request_id: int,
    data: StatusUpdate,
    session: Annotated[AsyncSession, Depends(get_session)],
    service: Annotated[LeaveRequestService, Depends(get_leave_request_service)],
    _: Annotated[bool, require_roles(UserRole.manager)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> LeaveRequestResponse:
    return await service.update_status(request_id, data, current_user, session)
