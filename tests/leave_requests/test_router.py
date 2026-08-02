from unittest.mock import AsyncMock, patch

import pytest

from src.auth.enums import UserRole
from src.leave_requests.enums import MessageSource

VALID_BODY = {
    "start_date": "2026-08-10",
    "end_date": "2026-08-12",
    "reason": "Family event",
}


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def patch_ai_approval():
    with patch(
        "src.leave_requests.service.generate_approval_message",
        new_callable=AsyncMock,
        return_value=("Enjoy your break, Amaka!", MessageSource.ai),
    ):
        yield


class TestCreateLeaveRequest:
    create_url = "/api/v1/leave-requests"

    async def test_employee_can_create_request(
        self, async_client, employee_user, auth_headers
    ):
        response = await async_client.post(
            self.create_url, json=VALID_BODY, headers=auth_headers(employee_user)
        )

        assert response.status_code == 201
        body = response.json()
        assert body["status"] == "success"
        assert body["data"]["status"] == "pending"
        assert body["data"]["employee_id"] == employee_user.id
        assert body["data"]["approval_message"] is None
        assert body["data"]["message_source"] is None

    async def test_manager_cannot_create_request_returns_403(
        self, async_client, manager_user, auth_headers
    ):
        response = await async_client.post(
            self.create_url, json=VALID_BODY, headers=auth_headers(manager_user)
        )

        assert response.status_code == 403
        assert response.json()["err_code"] == "insufficient_permission"

    async def test_no_token_returns_401(self, async_client):
        response = await async_client.post(self.create_url, json=VALID_BODY)

        assert response.status_code == 401
        assert response.json()["err_code"] == "unauthorized"

    async def test_refresh_token_returns_401(
        self, async_client, employee_user, refresh_token_for
    ):
        refresh_token = await refresh_token_for(employee_user)

        response = await async_client.post(
            self.create_url, json=VALID_BODY, headers=_bearer(refresh_token)
        )

        assert response.status_code == 401
        assert response.json()["err_code"] == "access_token_required"

    async def test_end_date_before_start_date_returns_422(
        self, async_client, employee_user, auth_headers
    ):
        response = await async_client.post(
            self.create_url,
            json={"start_date": "2026-08-12", "end_date": "2026-08-10"},
            headers=auth_headers(employee_user),
        )

        assert response.status_code == 422
        assert response.json()["status"] == "error"

    async def test_reason_too_long_returns_422(
        self, async_client, employee_user, auth_headers
    ):
        response = await async_client.post(
            self.create_url,
            json={
                "start_date": "2026-08-10",
                "end_date": "2026-08-12",
                "reason": "a" * 1001,
            },
            headers=auth_headers(employee_user),
        )

        assert response.status_code == 422
        assert response.json()["status"] == "error"

    async def test_missing_start_date_returns_422(
        self, async_client, employee_user, auth_headers
    ):
        response = await async_client.post(
            self.create_url,
            json={"end_date": "2026-08-12"},
            headers=auth_headers(employee_user),
        )

        assert response.status_code == 422
        assert response.json()["status"] == "error"


class TestListLeaveRequests:
    list_url = "/api/v1/leave-requests"

    async def test_employee_sees_own_requests_only(
        self,
        async_client,
        employee_user,
        make_user,
        make_leave_request,
        auth_headers,
    ):
        other = await make_user(
            email="other@example.com",
            name="Other Employee",
            role=UserRole.employee,
            password="password123",
        )
        first = await make_leave_request(employee_user)
        second = await make_leave_request(employee_user)
        await make_leave_request(other)

        response = await async_client.get(
            self.list_url, headers=auth_headers(employee_user)
        )

        assert response.status_code == 200
        ids = [item["id"] for item in response.json()["data"]]
        assert sorted(ids) == sorted([first.id, second.id])

    async def test_manager_sees_all_requests(
        self,
        async_client,
        employee_user,
        make_user,
        make_leave_request,
        manager_user,
        auth_headers,
    ):
        other = await make_user(
            email="other@example.com",
            name="Other Employee",
            role=UserRole.employee,
            password="password123",
        )
        await make_leave_request(employee_user)
        await make_leave_request(other)

        response = await async_client.get(
            self.list_url, headers=auth_headers(manager_user)
        )

        assert response.status_code == 200
        assert len(response.json()["data"]) == 2

    async def test_no_token_returns_401(self, async_client):
        response = await async_client.get(self.list_url)

        assert response.status_code == 401
        assert response.json()["err_code"] == "unauthorized"


class TestGetLeaveRequest:
    list_url = "/api/v1/leave-requests"

    async def test_owner_can_fetch_own_request(
        self, async_client, employee_user, make_leave_request, auth_headers
    ):
        request = await make_leave_request(employee_user)

        response = await async_client.get(
            f"{self.list_url}/{request.id}", headers=auth_headers(employee_user)
        )

        assert response.status_code == 200
        assert response.json()["data"]["id"] == request.id

    async def test_manager_can_fetch_any_request(
        self,
        async_client,
        employee_user,
        make_leave_request,
        manager_user,
        auth_headers,
    ):
        request = await make_leave_request(employee_user)

        response = await async_client.get(
            f"{self.list_url}/{request.id}", headers=auth_headers(manager_user)
        )

        assert response.status_code == 200
        assert response.json()["data"]["employee_id"] == employee_user.id

    async def test_nonexistent_request_returns_404(
        self, async_client, employee_user, auth_headers
    ):
        response = await async_client.get(
            f"{self.list_url}/999999", headers=auth_headers(employee_user)
        )

        assert response.status_code == 404
        assert response.json()["err_code"] == "leave_request_not_found"

    async def test_other_employees_request_returns_404(
        self, async_client, employee_user, make_user, make_leave_request, auth_headers
    ):
        other = await make_user(
            email="other@example.com",
            name="Other Employee",
            role=UserRole.employee,
            password="password123",
        )
        request = await make_leave_request(other)

        response = await async_client.get(
            f"{self.list_url}/{request.id}", headers=auth_headers(employee_user)
        )

        assert response.status_code == 404
        assert response.json()["err_code"] == "leave_request_not_found"

    async def test_no_token_returns_401(self, async_client):
        response = await async_client.get(f"{self.list_url}/1")

        assert response.status_code == 401
        assert response.json()["err_code"] == "unauthorized"


class TestUpdateLeaveRequestStatus:
    list_url = "/api/v1/leave-requests"

    async def test_approve_returns_ai_message(
        self,
        async_client,
        employee_user,
        make_leave_request,
        manager_user,
        auth_headers,
        patch_ai_approval,
    ):
        request = await make_leave_request(employee_user)

        response = await async_client.patch(
            f"{self.list_url}/{request.id}/status",
            json={"status": "approved"},
            headers=auth_headers(manager_user),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["data"]["status"] == "approved"
        assert body["data"]["message_source"] == "ai"
        assert body["data"]["approval_message"] == "Enjoy your break, Amaka!"
        assert body["data"]["reviewed_by"] == manager_user.id

    async def test_reject_returns_null_message_fields(
        self,
        async_client,
        employee_user,
        make_leave_request,
        manager_user,
        auth_headers,
    ):
        request = await make_leave_request(employee_user)

        response = await async_client.patch(
            f"{self.list_url}/{request.id}/status",
            json={"status": "rejected"},
            headers=auth_headers(manager_user),
        )

        assert response.status_code == 200
        body = response.json()
        assert body["data"]["status"] == "rejected"
        assert body["data"]["approval_message"] is None
        assert body["data"]["message_source"] is None
        assert body["data"]["reviewed_by"] == manager_user.id

    async def test_employee_cannot_review_returns_403(
        self, async_client, employee_user, make_leave_request, auth_headers
    ):
        request = await make_leave_request(employee_user)

        response = await async_client.patch(
            f"{self.list_url}/{request.id}/status",
            json={"status": "approved"},
            headers=auth_headers(employee_user),
        )

        assert response.status_code == 403
        assert response.json()["err_code"] == "insufficient_permission"

    async def test_nonexistent_request_returns_404(
        self, async_client, manager_user, auth_headers
    ):
        response = await async_client.patch(
            f"{self.list_url}/999999/status",
            json={"status": "approved"},
            headers=auth_headers(manager_user),
        )

        assert response.status_code == 404
        assert response.json()["err_code"] == "leave_request_not_found"

    async def test_already_reviewed_returns_409(
        self,
        async_client,
        employee_user,
        make_leave_request,
        manager_user,
        auth_headers,
        patch_ai_approval,
    ):
        request = await make_leave_request(employee_user)
        await async_client.patch(
            f"{self.list_url}/{request.id}/status",
            json={"status": "approved"},
            headers=auth_headers(manager_user),
        )

        response = await async_client.patch(
            f"{self.list_url}/{request.id}/status",
            json={"status": "approved"},
            headers=auth_headers(manager_user),
        )

        assert response.status_code == 409
        assert response.json()["err_code"] == "leave_request_already_reviewed"

    async def test_invalid_status_returns_422(
        self,
        async_client,
        employee_user,
        make_leave_request,
        manager_user,
        auth_headers,
    ):
        request = await make_leave_request(employee_user)

        response = await async_client.patch(
            f"{self.list_url}/{request.id}/status",
            json={"status": "pending"},
            headers=auth_headers(manager_user),
        )

        assert response.status_code == 422
        assert response.json()["status"] == "error"

    async def test_no_token_returns_401(self, async_client):
        response = await async_client.patch(
            f"{self.list_url}/1/status", json={"status": "approved"}
        )

        assert response.status_code == 401
        assert response.json()["err_code"] == "unauthorized"
