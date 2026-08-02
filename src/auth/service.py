from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.config import auth_settings
from src.auth.errors import (
    InvalidCredentials,
    InvalidToken,
    UserNotActive,
)
from src.auth.models import User
from src.auth.pipes import verify_password
from src.auth.redis import RedisService
from src.auth.repository import UserRepository
from src.auth.schemas import (
    LoginRequest,
    MessageResponse,
    TokenPairData,
    TokenPairResponse,
)
from src.auth.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
)
from src.core.custom_logging import get_logger

log = get_logger(__name__)


class AuthService:
    def __init__(
        self,
        user_repo: UserRepository,
        redis: RedisService,
    ) -> None:
        self.user_repo = user_repo
        self.redis = redis

    async def _issue_token_pair(self, user: User) -> TokenPairResponse:
        payload = {
            "user_id": str(user.uuid),
            "role": user.role.value,
        }
        access_token = create_access_token(payload)
        refresh_token = create_refresh_token(payload)

        refresh_claims = decode_token(refresh_token)

        if refresh_claims is None:
            log.error("Failed to decode freshly signed refresh token")
        else:
            await self.redis.add_jti_to_user_sessions(
                user.id,
                refresh_claims["jti"],
                expiry_seconds=auth_settings.AUTH_REFRESH_TOKEN_EXP_DAYS
                * 86400,  # 1 day in seconds
            )
        return TokenPairResponse(
            data=TokenPairData(access_token=access_token, refresh_token=refresh_token)
        )

    async def get_user_by_uuid(
        self, user_uuid: str, session: AsyncSession
    ) -> User | None:
        return await self.user_repo.get_by_uuid(user_uuid, session)

    async def is_refresh_token_valid(
        self, user_uuid: str, jti: str, session: AsyncSession
    ) -> bool:
        user = await self.user_repo.get_by_uuid(user_uuid, session)
        if user is None:
            return False
        return await self.redis.is_jti_in_user_sessions(user.id, jti)

    async def login(
        self, data: LoginRequest, session: AsyncSession
    ) -> TokenPairResponse:
        user = await self.user_repo.get_by_email(data.email, session)
        if user is None or not verify_password(data.password, user.password_hash):
            raise InvalidCredentials()
        if not user.is_active:
            raise UserNotActive()

        tokens = await self._issue_token_pair(user)

        await self.user_repo.update(
            user, {"last_login_at": datetime.now(timezone.utc)}, session
        )
        await session.commit()
        return tokens

    async def refresh(
        self, token_data: dict, session: AsyncSession
    ) -> TokenPairResponse:
        user_uuid = token_data["user"]["user_id"]
        old_jti = token_data["jti"]

        user = await self.user_repo.get_by_uuid(user_uuid, session)
        if user is None or not user.is_active:
            raise InvalidToken()

        await self.redis.remove_jti_from_user_sessions(user.id, old_jti)
        return await self._issue_token_pair(user)

    async def logout(self, token_data: dict, session: AsyncSession) -> MessageResponse:
        user = await self.user_repo.get_by_uuid(token_data["user"]["user_id"], session)
        if user is not None:
            await self.redis.remove_jti_from_user_sessions(user.id, token_data["jti"])
        return MessageResponse(message="Logged out successfully")

    async def logout_all(self, current_user: User) -> MessageResponse:
        await self.redis.delete_all_user_sessions(current_user.id)
        return MessageResponse(message="Logged out of all devices successfully")
