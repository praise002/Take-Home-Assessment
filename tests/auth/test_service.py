from unittest.mock import patch
from uuid import uuid4

import pytest

from src.auth.enums import UserRole
from src.auth.errors import InvalidCredentials, InvalidToken, UserNotActive
from src.auth.repository import UserRepository
from src.auth.schemas import LoginRequest
from src.auth.security import create_refresh_token, decode_token


def _refresh_claims(user):
    token = create_refresh_token({"user_id": str(user.uuid), "role": user.role.value})
    claims = decode_token(token)
    assert claims is not None
    return claims


class TestLoginService:
    async def test_login_returns_token_pair_and_updates_last_login(
        self,
        employee_user,
        db_session,
        redis,
        auth_service,
    ):
        result = await auth_service.login(
            LoginRequest(email=employee_user.email, password="password123"), db_session
        )

        assert result.data.access_token
        assert result.data.refresh_token
        assert result.data.token_type == "bearer"

        refreshed = await UserRepository().get_by_uuid(
            str(employee_user.uuid), db_session
        )
        assert refreshed is not None
        assert refreshed.last_login_at is not None

        claims = decode_token(result.data.refresh_token)
        assert claims is not None
        assert await redis.is_jti_in_user_sessions(employee_user.id, claims["jti"])

    async def test_login_wrong_password_raises_invalid_credentials(
        self,
        employee_user,
        db_session,
        redis,
        auth_service,
    ):
        with pytest.raises(InvalidCredentials):
            await auth_service.login(
                LoginRequest(email=employee_user.email, password="wrongpassword"),
                db_session,
            )

        refreshed = await UserRepository().get_by_uuid(
            str(employee_user.uuid), db_session
        )
        assert refreshed is not None
        assert refreshed.last_login_at is None
        assert await redis.get_user_session_count(employee_user.id) == 0

    async def test_login_unknown_email_raises_invalid_credentials(
        self,
        db_session,
        auth_service,
    ):
        with pytest.raises(InvalidCredentials):
            await auth_service.login(
                LoginRequest(email="nobody@example.com", password="password123"),
                db_session,
            )

    async def test_login_inactive_user_raises_user_not_active(
        self,
        inactive_user,
        db_session,
        redis,
        auth_service,
    ):
        with pytest.raises(UserNotActive):
            await auth_service.login(
                LoginRequest(email=inactive_user.email, password="password123"),
                db_session,
            )

        assert await redis.get_user_session_count(inactive_user.id) == 0

    async def test_login_normalizes_email(self, make_user, db_session, auth_service):
        await make_user(
            email="a@b.com",
            name="Case User",
            role=UserRole.employee,
            password="password123",
        )

        result = await auth_service.login(
            LoginRequest(email="A@B.COM", password="password123"), db_session
        )

        assert result.data.access_token
        assert result.data.refresh_token

    async def test_login_skips_redis_when_fresh_token_decode_fails(
        self,
        employee_user,
        db_session,
        redis,
        auth_service,
    ):
        with patch("src.auth.service.decode_token", return_value=None):
            result = await auth_service.login(
                LoginRequest(email=employee_user.email, password="password123"),
                db_session,
            )

        assert result.data.access_token
        assert result.data.refresh_token
        assert await redis.get_user_session_count(employee_user.id) == 0


class TestRefreshService:
    async def test_refresh_rotates_jti(
        self, manager_user, db_session, redis, auth_service
    ):
        old_claims = _refresh_claims(manager_user)
        await redis.add_jti_to_user_sessions(manager_user.id, old_claims["jti"], 3600)

        result = await auth_service.refresh(old_claims, db_session)

        new_claims = decode_token(result.data.refresh_token)
        assert new_claims is not None
        assert await redis.is_jti_in_user_sessions(manager_user.id, new_claims["jti"])
        assert not await redis.is_jti_in_user_sessions(
            manager_user.id, old_claims["jti"]
        )

    async def test_refresh_user_not_found_raises_invalid_token(
        self, db_session, auth_service
    ):
        claims = {
            "token_type": "refresh",
            "jti": "some-jti",
            "user": {"user_id": str(uuid4()), "role": UserRole.employee.value},
        }
        with pytest.raises(InvalidToken):
            await auth_service.refresh(claims, db_session)

    async def test_refresh_inactive_user_raises_invalid_token(
        self, inactive_user, db_session, redis, auth_service
    ):
        claims = _refresh_claims(inactive_user)
        await redis.add_jti_to_user_sessions(inactive_user.id, claims["jti"], 3600)

        with pytest.raises(InvalidToken):
            await auth_service.refresh(claims, db_session)

    async def test_refresh_invalidates_old_jti(
        self, employee_user, db_session, redis, auth_service
    ):
        old_claims = _refresh_claims(employee_user)
        await redis.add_jti_to_user_sessions(employee_user.id, old_claims["jti"], 3600)

        await auth_service.refresh(old_claims, db_session)

        assert not await redis.is_jti_in_user_sessions(
            employee_user.id, old_claims["jti"]
        )


class TestLogoutService:
    async def test_logout_removes_jti(
        self, employee_user, db_session, redis, auth_service
    ):
        claims = _refresh_claims(employee_user)
        await redis.add_jti_to_user_sessions(employee_user.id, claims["jti"], 3600)

        result = await auth_service.logout(claims, db_session)

        assert result.message == "Logged out successfully"
        assert not await redis.is_jti_in_user_sessions(employee_user.id, claims["jti"])

    async def test_logout_user_already_gone_does_not_touch_redis(
        self, make_user, db_session, redis, auth_service
    ):
        ghost = await make_user(
            email="ghost@example.com",
            name="Ghost",
            role=UserRole.employee,
            password="password123",
        )
        claims = _refresh_claims(ghost)
        await redis.add_jti_to_user_sessions(ghost.id, claims["jti"], 3600)

        await db_session.delete(ghost)
        await db_session.commit()

        result = await auth_service.logout(claims, db_session)

        assert result.message == "Logged out successfully"
        assert await redis.is_jti_in_user_sessions(ghost.id, claims["jti"])

    async def test_logout_preserves_other_sessions(
        self, employee_user, db_session, redis, auth_service
    ):
        first = _refresh_claims(employee_user)
        second = _refresh_claims(employee_user)
        await redis.add_jti_to_user_sessions(employee_user.id, first["jti"], 3600)
        await redis.add_jti_to_user_sessions(employee_user.id, second["jti"], 3600)

        await auth_service.logout(first, db_session)

        assert not await redis.is_jti_in_user_sessions(employee_user.id, first["jti"])
        assert await redis.is_jti_in_user_sessions(employee_user.id, second["jti"])


class TestLogoutAllService:
    async def test_logout_all_removes_all_sessions(
        self, employee_user, db_session, redis, auth_service
    ):
        first = _refresh_claims(employee_user)
        second = _refresh_claims(employee_user)
        await redis.add_jti_to_user_sessions(employee_user.id, first["jti"], 3600)
        await redis.add_jti_to_user_sessions(employee_user.id, second["jti"], 3600)

        result = await auth_service.logout_all(employee_user)

        assert result.message == "Logged out of all devices successfully"
        assert await redis.get_user_session_count(employee_user.id) == 0

    async def test_logout_all_with_no_sessions_still_succeeds(
        self, employee_user, auth_service
    ):
        result = await auth_service.logout_all(employee_user)

        assert result.message == "Logged out of all devices successfully"


class TestGetUserByUuid:
    async def test_returns_user_when_found(
        self, employee_user, db_session, auth_service
    ):
        user = await auth_service.get_user_by_uuid(str(employee_user.uuid), db_session)
        assert user is not None
        assert user.id == employee_user.id

    async def test_returns_none_when_not_found(self, db_session, auth_service):
        user = await auth_service.get_user_by_uuid(str(uuid4()), db_session)
        assert user is None


class TestIsRefreshTokenValid:
    async def test_valid_jti_returns_true(
        self, employee_user, db_session, redis, auth_service
    ):
        claims = _refresh_claims(employee_user)
        await redis.add_jti_to_user_sessions(employee_user.id, claims["jti"], 3600)

        assert (
            await auth_service.is_refresh_token_valid(
                str(employee_user.uuid), claims["jti"], db_session
            )
            is True
        )

    async def test_unknown_jti_returns_false(
        self, employee_user, db_session, auth_service
    ):
        assert (
            await auth_service.is_refresh_token_valid(
                str(employee_user.uuid), "never-registered-jti", db_session
            )
            is False
        )

    async def test_unknown_user_returns_false(self, db_session, auth_service):
        assert (
            await auth_service.is_refresh_token_valid(
                str(uuid4()), "some-jti", db_session
            )
            is False
        )
