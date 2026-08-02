from sqlalchemy.ext.asyncio import AsyncSession

from src.ai.provider import generate_approval_message
from src.auth.enums import UserRole
from src.auth.models import User
from src.core.custom_logging import get_logger
from src.leave_requests.enums import LeaveStatus
from src.leave_requests.exceptions import (
    LeaveRequestAlreadyReviewed,
    LeaveRequestNotFound,
)
from src.leave_requests.models import LeaveRequest
from src.leave_requests.repository import LeaveRequestRepository
from src.leave_requests.schemas import (
    LeaveRequestCreate,
    LeaveRequestCreatedResponse,
    LeaveRequestDetailResponse,
    LeaveRequestListResponse,
    LeaveRequestResponse,
    LeaveRequestStatusUpdateResponse,
    StatusUpdate,
)

log = get_logger(__name__)


class LeaveRequestService:
    def __init__(self, repo: LeaveRequestRepository) -> None:
        self.repo = repo

    async def create(
        self, data: LeaveRequestCreate, employee: User, session: AsyncSession
    ) -> LeaveRequestCreatedResponse:
        request = LeaveRequest(
            employee_id=employee.id,
            start_date=data.start_date,
            end_date=data.end_date,
            reason=data.reason,
        )
        request = await self.repo.create(request, session)
        request_id = request.id
        await session.commit()
        return LeaveRequestCreatedResponse(
            data=await self._load_and_map(request_id, session)
        )

    async def list(
        self, current_user: User, session: AsyncSession
    ) -> LeaveRequestListResponse:
        if current_user.role == UserRole.manager:
            requests = await self.repo.list_all(session)
        else:
            requests = await self.repo.list_for_employee(current_user.id, session)
        return LeaveRequestListResponse(
            data=[LeaveRequestResponse.from_model(request) for request in requests]
        )

    async def get(
        self, request_id: int, current_user: User, session: AsyncSession
    ) -> LeaveRequestDetailResponse:
        request = await self._get_visible(request_id, current_user, session)
        return LeaveRequestDetailResponse(data=LeaveRequestResponse.from_model(request))

    async def update_status(
        self,
        request_id: int,
        data: StatusUpdate,
        manager: User,
        session: AsyncSession,
    ) -> LeaveRequestStatusUpdateResponse:
        request = await self.repo.get_by_id(request_id, session)
        if request is None:
            raise LeaveRequestNotFound()
        if request.status != LeaveStatus.pending:
            raise LeaveRequestAlreadyReviewed()

        new_status = LeaveStatus(data.status)
        if new_status == LeaveStatus.approved:
            approval_message, message_source = await generate_approval_message(
                request.employee.name,
                request.start_date,
                request.end_date,
                manager.name,
            )
        else:
            approval_message, message_source = None, None

        request.status = new_status
        request.approval_message = approval_message
        request.message_source = message_source
        request.reviewed_by = manager.id
        await session.commit()
        return LeaveRequestStatusUpdateResponse(
            data=await self._load_and_map(request_id, session)
        )

    # async def _get_visible(
    #     self, request_id: int, current_user: User, session: AsyncSession
    # ) -> LeaveRequest:
    #     request = await self.repo.get_by_id(request_id, session)
    #     if request is None:
    #         raise LeaveRequestNotFound()
    #     if (
    #         current_user.role != UserRole.manager
    #         and request.employee_id != current_user.id
    #     ):
    #         raise LeaveRequestNotFound()
    #     return request

    async def _get_visible(
        self, request_id: int, current_user: User, session: AsyncSession
    ) -> LeaveRequest:
        request = await self.repo.get_by_id(request_id, session)
        if request is None:
            raise LeaveRequestNotFound()
        is_manager = current_user.role == UserRole.manager
        is_owner = request.employee_id == current_user.id
        if not (is_manager or is_owner):
            raise LeaveRequestNotFound()
        return request

    async def _load_and_map(
        self, request_id: int, session: AsyncSession
    ) -> LeaveRequestResponse:
        request = await self.repo.get_by_id(request_id, session)
        if request is None:
            raise LeaveRequestNotFound()
        return LeaveRequestResponse.from_model(request)
