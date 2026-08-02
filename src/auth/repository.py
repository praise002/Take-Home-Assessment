from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.models import User


class UserRepository:
    async def create(self, user: User, session: AsyncSession) -> User:
        session.add(user)
        await session.flush()
        return user

    async def get_by_id(self, user_id: int, session: AsyncSession) -> User | None:
        result = await session.execute(select(User).where(User.id == user_id))
        return result.scalars().first()

    async def get_by_uuid(self, user_uuid: str, session: AsyncSession) -> User | None:
        result = await session.execute(select(User).where(User.uuid == user_uuid))
        return result.scalars().first()

    async def get_by_email(self, email: str, session: AsyncSession) -> User | None:
        result = await session.execute(select(User).where(User.email == email))
        return result.scalars().first()

    async def exists_by_email(self, email: str, session: AsyncSession) -> bool:
        return await self.get_by_email(email, session) is not None

    async def update(self, user: User, data: dict, session: AsyncSession) -> User:
        IMMUTABLE_FIELDS = {"id", "uuid", "is_superuser", "is_active"}

        for key, value in data.items():
            if key not in IMMUTABLE_FIELDS and hasattr(user, key):
                setattr(user, key, value)
        await session.flush()
        return user
