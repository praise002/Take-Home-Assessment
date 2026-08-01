from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.leave_requests.models import LeaveRequest


class LeaveRequestRepository:
    async def create(
        self, request: LeaveRequest, session: AsyncSession
    ) -> LeaveRequest:
        session.add(request)
        await session.flush()
        return request

    async def get_by_id(
        self, request_id: int, session: AsyncSession
    ) -> LeaveRequest | None:
        result = await session.execute(
            select(LeaveRequest)
            .options(
                selectinload(LeaveRequest.employee),
                selectinload(LeaveRequest.reviewer),
            )
            .where(LeaveRequest.id == request_id)
        )
        return result.scalars().first()

    async def list_for_employee(
        self, employee_id: int, session: AsyncSession
    ) -> list[LeaveRequest]:
        result = await session.execute(
            select(LeaveRequest)
            .options(selectinload(LeaveRequest.employee))
            .where(LeaveRequest.employee_id == employee_id)
            .order_by(LeaveRequest.created_at.desc())
        )
        return list(result.scalars().all())

    async def list_all(self, session: AsyncSession) -> list[LeaveRequest]:
        result = await session.execute(
            select(LeaveRequest)
            .options(selectinload(LeaveRequest.employee))
            .order_by(LeaveRequest.created_at.desc())
        )
        return list(result.scalars().all())
