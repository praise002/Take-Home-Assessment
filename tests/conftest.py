import os
from collections.abc import AsyncGenerator, Callable, Coroutine
from datetime import date, datetime, timedelta, timezone

import jwt
import pytest
from httpx import ASGITransport, AsyncClient
from redis import asyncio as aioredis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer

import src.db.models  # noqa: F401
from src.auth.config import auth_settings
from src.auth.enums import UserRole
from src.auth.models import User
from src.auth.pipes import hash_password
from src.auth.redis import RedisService
from src.auth.repository import UserRepository
from src.auth.security import create_access_token, create_refresh_token, decode_token
from src.auth.service import AuthService
from src.db.base import Base
from src.leave_requests.models import LeaveRequest
from src.leave_requests.repository import LeaveRequestRepository
from src.leave_requests.service import LeaveRequestService

# Sensible defaults so the settings singletons (src.config, src.auth.config)
# can be imported even without a .env file. set_test_env overrides the DB and
# Redis URLs with the real container URLs before any connection is made.
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-tests")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault(
    "DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/tests"
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")

FAKE_UUID = "00000000-0000-0000-0000-000000000000"


@pytest.fixture(scope="session")
def postgres_container():
    with PostgresContainer("postgres:15") as postgres:
        yield postgres


@pytest.fixture(scope="session")
def redis_container():
    with RedisContainer("redis:7") as redis:
        yield redis


@pytest.fixture(scope="session", autouse=True)
def set_test_env(postgres_container, redis_container):
    """Point DATABASE_URL / REDIS_URL at the test containers before the app
    or any engine is built."""
    sync_url = postgres_container.get_connection_url()
    async_url = sync_url.replace("postgresql+psycopg2://", "postgresql+asyncpg://")
    if async_url.startswith("postgresql://"):
        async_url = async_url.replace("postgresql://", "postgresql+asyncpg://", 1)

    os.environ["DATABASE_URL"] = async_url
    os.environ["REDIS_URL"] = (
        f"redis://{redis_container.get_container_host_ip()}"
        f":{redis_container.get_exposed_port(6379)}"
    )
    os.environ["ENVIRONMENT"] = "test"
    yield


@pytest.fixture(scope="session")
async def async_engine(postgres_container, set_test_env):
    host = postgres_container.get_container_host_ip()
    port = postgres_container.get_exposed_port(5432)
    user = postgres_container.username
    password = postgres_container.password
    db = postgres_container.dbname

    async_url = f"postgresql+asyncpg://{user}:{password}@{host}:{port}/{db}"
    engine = create_async_engine(async_url, echo=False, poolclass=NullPool)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.fixture(scope="function")
async def db_session(async_engine) -> AsyncGenerator[AsyncSession, None]:
    async_session = async_sessionmaker(
        bind=async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with async_session() as session:
        yield session
        await session.rollback()
        async with async_engine.begin() as conn:
            await conn.execute(
                text('TRUNCATE TABLE "user", leave_request RESTART IDENTITY CASCADE')
            )


@pytest.fixture(scope="session")
async def async_client(async_engine, set_test_env) -> AsyncGenerator[AsyncClient, None]:
    from src.db.database import get_session
    from src.main import app

    async def override_get_session() -> AsyncGenerator[AsyncSession, None]:
        async_session = async_sessionmaker(
            bind=async_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        async with async_session() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        yield client

    app.dependency_overrides.clear()


@pytest.fixture(scope="session")
def app_instance(async_engine, set_test_env):
    from src.db.database import get_session
    from src.main import app

    async def override_get_session():
        async_session = async_sessionmaker(
            bind=async_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        async with async_session() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    return app


@pytest.fixture(autouse=True)
async def setup_redis(app_instance):
    redis_client = aioredis.from_url(
        os.environ["REDIS_URL"], encoding="utf-8", decode_responses=True
    )
    app_instance.state.redis = RedisService(redis_client)
    yield
    await redis_client.flushdb()
    await redis_client.aclose()


@pytest.fixture
def redis(app_instance) -> RedisService:
    return app_instance.state.redis


@pytest.fixture(scope="function")
def raw_redis_client(redis_container):
    import redis as redis_sync

    client = redis_sync.Redis(
        host=redis_container.get_container_host_ip(),
        port=redis_container.get_exposed_port(6379),
        decode_responses=True,
    )
    yield client
    client.flushall()


# Users


@pytest.fixture
async def make_user(db_session):
    async def _make(
        *,
        email: str,
        name: str,
        role: UserRole,
        password: str,
        is_active: bool = True,
    ) -> User:
        user = User(
            email=email,
            name=name,
            role=role,
            password_hash=hash_password(password),
            is_active=is_active,
        )
        created = await UserRepository().create(user, db_session)
        await db_session.commit()
        return created

    return _make


@pytest.fixture
async def employee_user(make_user) -> User:
    return await make_user(
        email="employee@example.com",
        name="Amaka Obi",
        role=UserRole.employee,
        password="password123",
    )


@pytest.fixture
async def manager_user(make_user) -> User:
    return await make_user(
        email="manager@example.com",
        name="Chidi Eze",
        role=UserRole.manager,
        password="password123",
    )


@pytest.fixture
async def inactive_user(make_user) -> User:
    return await make_user(
        email="inactive@example.com",
        name="Inactive User",
        role=UserRole.employee,
        password="password123",
        is_active=False,
    )


# Tokens / auth headers


@pytest.fixture
def access_token() -> Callable[[User], str]:
    def _make(user: User) -> str:
        return create_access_token({"user_id": str(user.uuid), "role": user.role.value})

    return _make


@pytest.fixture
async def refresh_token_for(redis) -> Callable[..., Coroutine[object, object, str]]:
    async def _make(user: User, *, register: bool = True) -> str:
        token = create_refresh_token(
            {"user_id": str(user.uuid), "role": user.role.value}
        )
        if register:
            claims = decode_token(token)
            assert claims is not None
            await redis.add_jti_to_user_sessions(
                user.id, claims["jti"], expiry_seconds=3600
            )
        return token

    return _make


@pytest.fixture
def auth_headers(access_token) -> Callable[[User], dict[str, str]]:
    def _make(user: User) -> dict[str, str]:
        return {"Authorization": f"Bearer {access_token(user)}"}

    return _make


@pytest.fixture
def expired_access_token() -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "token_type": "access",
        "iat": now,
        "exp": now - timedelta(minutes=30),
        "jti": "expired-access-jti",
        "user": {"user_id": FAKE_UUID, "role": UserRole.employee.value},
    }
    return jwt.encode(
        payload,
        auth_settings.AUTH_JWT_SECRET,
        algorithm=auth_settings.AUTH_JWT_ALGORITHM,
    )


@pytest.fixture
def expired_refresh_token() -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "token_type": "refresh",
        "iat": now,
        "exp": now - timedelta(hours=1),
        "jti": "expired-refresh-jti",
        "user": {"user_id": FAKE_UUID, "role": UserRole.employee.value},
    }
    return jwt.encode(
        payload,
        auth_settings.AUTH_JWT_SECRET,
        algorithm=auth_settings.AUTH_JWT_ALGORITHM,
    )


# Leave requests


@pytest.fixture
async def make_leave_request(db_session):
    async def _make(employee: User, **overrides) -> LeaveRequest:
        request = LeaveRequest(
            employee_id=employee.id,
            start_date=overrides.pop("start_date", date(2026, 8, 10)),
            end_date=overrides.pop("end_date", date(2026, 8, 12)),
            reason=overrides.pop("reason", None),
            **overrides,
        )
        created = await LeaveRequestRepository().create(request, db_session)
        await db_session.commit()
        return created

    return _make


# Services


@pytest.fixture
def auth_service(redis) -> AuthService:
    return AuthService(user_repo=UserRepository(), redis=redis)


@pytest.fixture
def leave_service() -> LeaveRequestService:
    return LeaveRequestService(repo=LeaveRequestRepository())
