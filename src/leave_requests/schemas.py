from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator
from typing_extensions import Self

from src.core.schemas import SuccessResponse
from src.leave_requests.enums import LeaveStatus, MessageSource
from src.leave_requests.models import LeaveRequest

REASON_MAX_LENGTH = 1000


class LeaveRequestCreate(BaseModel):
    start_date: date
    end_date: date
    reason: str | None = Field(default=None, max_length=REASON_MAX_LENGTH)

    @model_validator(mode="after")
    def _validate_date_range(self) -> Self:
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date")
        return self


class LeaveRequestResponse(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    start_date: date
    end_date: date
    reason: str | None
    status: LeaveStatus
    approval_message: str | None
    message_source: MessageSource | None
    reviewed_by: int | None
    created_at: datetime

    @classmethod
    def from_model(cls, request: LeaveRequest) -> Self:
        return cls(
            id=request.id,
            employee_id=request.employee_id,
            employee_name=request.employee.name,
            start_date=request.start_date,
            end_date=request.end_date,
            reason=request.reason,
            status=request.status,
            approval_message=request.approval_message,
            message_source=request.message_source,
            reviewed_by=request.reviewed_by,
            created_at=request.created_at,
        )


class StatusUpdate(BaseModel):
    status: Literal["approved", "rejected"]


class LeaveRequestCreatedResponse(SuccessResponse[LeaveRequestResponse]):
    message: str = "Leave request created successfully"


class LeaveRequestListResponse(SuccessResponse[list[LeaveRequestResponse]]):
    message: str = "Leave requests retrieved successfully"


class LeaveRequestDetailResponse(SuccessResponse[LeaveRequestResponse]):
    message: str = "Leave request retrieved successfully"


class LeaveRequestStatusUpdateResponse(SuccessResponse[LeaveRequestResponse]):
    message: str = "Leave request status updated successfully"
