import logging

from sqlalchemy import select

from src.auth.enums import UserRole
from src.auth.models import User
from src.auth.pipes import hash_password
from src.config import settings
from src.db.database import async_session_maker

log = logging.getLogger(__name__)

DEFAULT_CREDENTIALS = [
    {
        "email": settings.SEED_MANAGER_EMAIL,
        "password": settings.SEED_MANAGER_PASSWORD,
        "name": "Chidi Eze",
        "role": UserRole.manager,
    },
    {
        "email": settings.SEED_EMPLOYEE_EMAIL,
        "password": settings.SEED_EMPLOYEE_PASSWORD,
        "name": "Amaka Obi",
        "role": UserRole.employee,
    },
    {
        "email": "nkechi.okafor@example.com",
        "password": "changeme123",
        "name": "Nkechi Okafor",
        "role": UserRole.employee,
    },
]


async def seed_users() -> None:
    """Create the seed users if they don't already exist.

    Runs on app startup so a reviewer can log in immediately with the
    known credentials printed to the logs.
    """
    async with async_session_maker() as session:
        for cred in DEFAULT_CREDENTIALS:
            result = await session.execute(
                select(User).where(User.email == cred["email"])
            )
            if result.scalars().first() is not None:
                continue

            user = User(
                email=cred["email"],
                name=cred["name"],
                role=cred["role"],
                password_hash=hash_password(cred["password"]),
                is_active=True,
            )
            session.add(user)
            log.info(
                "seeded_user",
            )
        await session.commit()
