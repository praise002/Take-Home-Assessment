import pytest

from src.auth.security import create_refresh_token, decode_token


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class TestLogin:
    login_url = "/api/v1/auth/login"

    async def test_login_valid_credentials_returns_token_pair(
        self, async_client, employee_user
    ):
        response = await async_client.post(
            self.login_url,
            json={"email": employee_user.email, "password": "password123"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "success"
        assert body["data"]["access_token"]
        assert body["data"]["refresh_token"]
        assert body["data"]["token_type"] == "bearer"

    async def test_login_wrong_password_returns_401(self, async_client, employee_user):
        response = await async_client.post(
            self.login_url,
            json={"email": employee_user.email, "password": "wrongpassword"},
        )

        assert response.status_code == 401
        assert response.json()["err_code"] == "invalid_email_or_password"

    async def test_login_inactive_user_returns_403(self, async_client, inactive_user):
        response = await async_client.post(
            self.login_url,
            json={"email": inactive_user.email, "password": "password123"},
        )

        assert response.status_code == 403
        assert response.json()["err_code"] == "user_not_active"

    @pytest.mark.parametrize(
        ("payload", "field"),
        [
            ({"email": "employee@example.com"}, "password"),
            ({"email": "not-an-email", "password": "password123"}, "email"),
            ({"email": "employee@example.com", "password": "short"}, "password"),
        ],
    )
    async def test_login_invalid_payload_returns_422(
        self, async_client, payload, field
    ):
        response = await async_client.post(self.login_url, json=payload)

        assert response.status_code == 422
        body = response.json()
        assert body["status"] == "error"
        assert body["message"] == "Validation error"
        assert any(error["field"] == field for error in body["errors"])


class TestRefresh:
    refresh_url = "/api/v1/auth/refresh"

    async def test_refresh_valid_token_returns_new_token_pair(
        self, async_client, manager_user, refresh_token_for
    ):
        refresh_token = await refresh_token_for(manager_user)

        response = await async_client.post(
            self.refresh_url, headers=_bearer(refresh_token)
        )

        assert response.status_code == 200
        body = response.json()
        assert body["data"]["access_token"]
        assert body["data"]["refresh_token"]
        assert body["data"]["token_type"] == "bearer"

    async def test_refresh_no_token_returns_401(self, async_client):
        response = await async_client.post(self.refresh_url)

        assert response.status_code == 401
        assert response.json()["err_code"] == "unauthorized"

    async def test_refresh_bad_token_returns_401(self, async_client):
        response = await async_client.post(
            self.refresh_url, headers=_bearer("garbage.token")
        )

        assert response.status_code == 401
        assert response.json()["err_code"] == "invalid_token"

    async def test_refresh_with_access_token_returns_401(
        self, async_client, employee_user, auth_headers
    ):
        response = await async_client.post(
            self.refresh_url, headers=auth_headers(employee_user)
        )

        assert response.status_code == 401
        assert response.json()["err_code"] == "refresh_token_required"

    async def test_refresh_expired_token_returns_401(
        self, async_client, expired_refresh_token
    ):
        response = await async_client.post(
            self.refresh_url, headers=_bearer(expired_refresh_token)
        )

        assert response.status_code == 401
        assert response.json()["err_code"] == "invalid_token"

    async def test_refresh_revoked_jti_returns_401(
        self, async_client, manager_user, redis, refresh_token_for
    ):
        refresh_token = await refresh_token_for(manager_user)
        claims = decode_token(refresh_token)
        assert claims is not None
        await redis.remove_jti_from_user_sessions(manager_user.id, claims["jti"])

        response = await async_client.post(
            self.refresh_url, headers=_bearer(refresh_token)
        )

        assert response.status_code == 401
        assert response.json()["err_code"] == "invalid_token"


class TestLogout:
    logout_url = "/api/v1/auth/logout"

    async def test_logout_valid_token_removes_jti(
        self, async_client, employee_user, redis, refresh_token_for
    ):
        refresh_token = await refresh_token_for(employee_user)
        claims = decode_token(refresh_token)
        assert claims is not None

        response = await async_client.post(
            self.logout_url, headers=_bearer(refresh_token)
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "success"
        assert body["message"] == "Logged out successfully"
        assert not await redis.is_jti_in_user_sessions(employee_user.id, claims["jti"])

    async def test_logout_no_token_returns_401(self, async_client):
        response = await async_client.post(self.logout_url)

        assert response.status_code == 401
        assert response.json()["err_code"] == "unauthorized"

    async def test_logout_with_access_token_returns_401(
        self, async_client, employee_user, auth_headers
    ):
        response = await async_client.post(
            self.logout_url, headers=auth_headers(employee_user)
        )

        assert response.status_code == 401
        assert response.json()["err_code"] == "refresh_token_required"

    async def test_logout_expired_token_returns_401(
        self, async_client, expired_refresh_token
    ):
        response = await async_client.post(
            self.logout_url, headers=_bearer(expired_refresh_token)
        )

        assert response.status_code == 401
        assert response.json()["err_code"] == "invalid_token"

    async def test_logout_with_same_token_twice_returns_401_second_time(
        self, async_client, employee_user, refresh_token_for
    ):
        refresh_token = await refresh_token_for(employee_user)

        first = await async_client.post(self.logout_url, headers=_bearer(refresh_token))
        assert first.status_code == 200

        second = await async_client.post(
            self.logout_url, headers=_bearer(refresh_token)
        )
        assert second.status_code == 401
        assert second.json()["err_code"] == "invalid_token"


class TestLogoutAll:
    logout_all_url = "/api/v1/auth/logout-all"

    async def test_logout_all_removes_every_session(
        self, async_client, employee_user, redis, auth_headers, refresh_token_for
    ):
        await refresh_token_for(employee_user)
        await refresh_token_for(employee_user)

        response = await async_client.post(
            self.logout_all_url, headers=auth_headers(employee_user)
        )

        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "success"
        assert body["message"] == "Logged out of all devices successfully"
        assert await redis.get_user_session_count(employee_user.id) == 0

    async def test_logout_all_no_token_returns_401(self, async_client):
        response = await async_client.post(self.logout_all_url)

        assert response.status_code == 401
        assert response.json()["err_code"] == "unauthorized"

    async def test_logout_all_with_refresh_token_returns_401(
        self, async_client, employee_user
    ):
        refresh_token = create_refresh_token(
            {"user_id": str(employee_user.uuid), "role": employee_user.role.value}
        )

        response = await async_client.post(
            self.logout_all_url, headers=_bearer(refresh_token)
        )

        assert response.status_code == 401
        assert response.json()["err_code"] == "access_token_required"

    async def test_logout_all_expired_access_token_returns_401(
        self, async_client, expired_access_token
    ):
        response = await async_client.post(
            self.logout_all_url, headers=_bearer(expired_access_token)
        )

        assert response.status_code == 401
        assert response.json()["err_code"] == "invalid_token"

    async def test_logout_all_inactive_user_returns_403(
        self, async_client, inactive_user, auth_headers
    ):
        response = await async_client.post(
            self.logout_all_url, headers=auth_headers(inactive_user)
        )

        assert response.status_code == 403
        assert response.json()["err_code"] == "user_not_active"
