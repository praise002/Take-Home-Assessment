from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from src.ai.fallback import build_template_message
from src.auth.enums import UserRole
from src.leave_requests.enums import LeaveStatus, MessageSource
from src.leave_requests.exceptions import (
    LeaveRequestAlreadyReviewed,
    LeaveRequestNotFound,
)
from src.leave_requests.repository import LeaveRequestRepository
from src.leave_requests.schemas import LeaveRequestCreate, StatusUpdate


class TestCreateLeaveRequest:
    async def test_create_returns_pending_response_and_commits(
        self, employee_user, db_session, leave_service
    ):
        result = await leave_service.create(
            LeaveRequestCreate(
                start_date=date(2026, 8, 10),
                end_date=date(2026, 8, 12),
                reason="Family event",
            ),
            employee_user,
            db_session,
        )

        data = result.data
        assert data.employee_id == employee_user.id
        assert data.employee_name == employee_user.name
        assert data.status == LeaveStatus.pending
        assert data.approval_message is None
        assert data.message_source is None
        assert data.reviewed_by is None

        row = await LeaveRequestRepository().get_by_id(data.id, db_session)
        assert row is not None
        assert row.employee_id == employee_user.id
        assert row.reason == "Family event"

    async def test_create_reason_is_optional(
        self, employee_user, db_session, leave_service
    ):
        result = await leave_service.create(
            LeaveRequestCreate(
                start_date=date(2026, 8, 10),
                end_date=date(2026, 8, 12),
                reason=None,
            ),
            employee_user,
            db_session,
        )

        assert result.data.reason is None

    async def test_create_end_date_before_start_date_raises_validation_error(self):
        with pytest.raises(ValidationError):
            LeaveRequestCreate(
                start_date=date(2026, 8, 12),
                end_date=date(2026, 8, 10),
                reason=None,
            )


class TestListLeaveRequests:
    async def test_employee_sees_own_requests_only(
        self,
        employee_user,
        make_user,
        make_leave_request,
        db_session,
        leave_service,
    ):
        other = await make_user(
            email="other@example.com",
            name="Other Employee",
            role=UserRole.employee,
            password="password123",
        )
        older = await make_leave_request(
            employee_user, created_at=datetime(2026, 1, 1, tzinfo=timezone.utc)
        )
        newer = await make_leave_request(
            employee_user, created_at=datetime(2026, 1, 2, tzinfo=timezone.utc)
        )
        await make_leave_request(other)

        result = await leave_service.list(employee_user, db_session)

        assert [item.id for item in result.data] == [newer.id, older.id]
        assert all(item.employee_id == employee_user.id for item in result.data)

    async def test_manager_sees_all_requests(
        self,
        employee_user,
        make_user,
        make_leave_request,
        manager_user,
        db_session,
        leave_service,
    ):
        other = await make_user(
            email="other@example.com",
            name="Other Employee",
            role=UserRole.employee,
            password="password123",
        )
        await make_leave_request(employee_user)
        await make_leave_request(employee_user)
        await make_leave_request(other)

        result = await leave_service.list(manager_user, db_session)

        assert len(result.data) == 3
        assert result.data[0].created_at >= result.data[-1].created_at

    async def test_list_is_empty_when_no_requests_exist(
        self, employee_user, db_session, leave_service
    ):
        result = await leave_service.list(employee_user, db_session)

        assert result.data == []


class TestGetLeaveRequest:
    async def test_owner_can_fetch_own_request(
        self, employee_user, make_leave_request, db_session, leave_service
    ):
        request = await make_leave_request(employee_user)

        result = await leave_service.get(request.id, employee_user, db_session)

        assert result.data.id == request.id
        assert result.data.employee_id == employee_user.id

    async def test_manager_can_fetch_any_request(
        self, employee_user, make_leave_request, manager_user, db_session, leave_service
    ):
        request = await make_leave_request(employee_user)

        result = await leave_service.get(request.id, manager_user, db_session)

        assert result.data.id == request.id

    async def test_nonexistent_request_raises_not_found(
        self, employee_user, db_session, leave_service
    ):
        with pytest.raises(LeaveRequestNotFound):
            await leave_service.get(999999, employee_user, db_session)

    async def test_other_employees_request_raises_not_found(
        self, make_user, make_leave_request, employee_user, db_session, leave_service
    ):
        other = await make_user(
            email="other@example.com",
            name="Other Employee",
            role=UserRole.employee,
            password="password123",
        )
        request = await make_leave_request(other)

        with pytest.raises(LeaveRequestNotFound):
            await leave_service.get(request.id, employee_user, db_session)


class TestUpdateLeaveRequestStatus:
    async def test_approve_with_ai_message(
        self, employee_user, make_leave_request, manager_user, db_session, leave_service
    ):
        request = await make_leave_request(employee_user)

        with patch(
            "src.leave_requests.service.generate_approval_message",
            new_callable=AsyncMock,
            return_value=("Enjoy your break, Amaka!", MessageSource.ai),
        ):
            result = await leave_service.update_status(
                request.id,
                StatusUpdate(status="approved"),
                manager_user,
                db_session,
            )

        data = result.data
        assert data.status == LeaveStatus.approved
        assert data.approval_message == "Enjoy your break, Amaka!"
        assert data.message_source == MessageSource.ai
        assert data.reviewed_by == manager_user.id

    async def test_approve_falls_back_to_template_when_ai_fails(
        self, employee_user, make_leave_request, manager_user, db_session, leave_service
    ):
        request = await make_leave_request(employee_user)

        with patch(
            "src.ai.provider._get_client", side_effect=RuntimeError("provider down")
        ):
            result = await leave_service.update_status(
                request.id,
                StatusUpdate(status="approved"),
                manager_user,
                db_session,
            )

        data = result.data
        expected = build_template_message(
            employee_user.name, request.start_date, request.end_date, manager_user.name
        )
        assert data.status == LeaveStatus.approved
        assert data.approval_message == expected
        assert data.message_source == MessageSource.template
        assert data.reviewed_by == manager_user.id

    async def test_reject_does_not_call_ai(
        self, employee_user, make_leave_request, manager_user, db_session, leave_service
    ):
        request = await make_leave_request(employee_user)

        with patch(
            "src.leave_requests.service.generate_approval_message",
            new_callable=AsyncMock,
        ) as mocked:
            result = await leave_service.update_status(
                request.id,
                StatusUpdate(status="rejected"),
                manager_user,
                db_session,
            )

        mocked.assert_not_awaited()
        assert result.data.status == LeaveStatus.rejected
        assert result.data.approval_message is None
        assert result.data.message_source is None
        assert result.data.reviewed_by == manager_user.id

    async def test_nonexistent_request_raises_not_found(
        self, manager_user, db_session, leave_service
    ):
        with pytest.raises(LeaveRequestNotFound):
            await leave_service.update_status(
                999999,
                StatusUpdate(status="approved"),
                manager_user,
                db_session,
            )

    async def test_already_reviewed_request_raises_already_reviewed(
        self, employee_user, make_leave_request, manager_user, db_session, leave_service
    ):
        request = await make_leave_request(employee_user)

        with patch(
            "src.leave_requests.service.generate_approval_message",
            new_callable=AsyncMock,
            return_value=("Enjoy your break, Amaka!", MessageSource.ai),
        ):
            await leave_service.update_status(
                request.id,
                StatusUpdate(status="approved"),
                manager_user,
                db_session,
            )
            with pytest.raises(LeaveRequestAlreadyReviewed):
                await leave_service.update_status(
                    request.id,
                    StatusUpdate(status="approved"),
                    manager_user,
                    db_session,
                )

    async def test_invalid_status_value_raises_validation_error(self):
        with pytest.raises(ValidationError):
            StatusUpdate.model_validate({"status": "pending"})
