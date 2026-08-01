from typing import Any, cast

from redis import asyncio as aioredis

_USER_SESSIONS_KEY = "user_sessions:{user_id}"


class RedisService:
    def __init__(self, client: aioredis.Redis):
        self.client = client

    async def add_jti_to_user_sessions(
        self, user_id: int, jti: str, expiry_seconds: int
    ) -> None:
        key = _USER_SESSIONS_KEY.format(user_id=user_id)
        await cast(Any, self.client.sadd(key, jti))
        await self.client.expire(key, expiry_seconds)

    async def remove_jti_from_user_sessions(self, user_id: int, jti: str) -> None:
        key = _USER_SESSIONS_KEY.format(user_id=user_id)
        await cast(Any, self.client.srem(key, jti))

    async def is_jti_in_user_sessions(self, user_id: int, jti: str) -> bool:
        key = _USER_SESSIONS_KEY.format(user_id=user_id)
        is_member = await cast(Any, self.client.sismember(key, jti))
        return bool(is_member)

    async def delete_all_user_sessions(self, user_id: int) -> None:
        await self.client.delete(_USER_SESSIONS_KEY.format(user_id=user_id))

    async def get_user_session_count(self, user_id: int) -> int:
        count = await cast(
            Any, self.client.scard(_USER_SESSIONS_KEY.format(user_id=user_id))
        )
        return int(count)
