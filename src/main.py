from contextlib import asynccontextmanager

import asyncpg
from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.routing import APIRoute
from redis import asyncio as aioredis
from tenacity import retry, stop_after_delay, wait_fixed

from src.auth.redis import RedisService
from src.auth.router import router as auth_router
from src.auth.seed import seed_users
from src.config import settings
from src.core.custom_logging import get_logger, setup_logging
from src.core.error_registry import register_all_error_handlers
from src.db.database import init_db
from src.leave_requests.router import router as leave_request_router
from src.middleware import register_middleware

setup_logging()


def custom_generate_unique_id(route: APIRoute) -> str:
    tag = route.tags[0] if route.tags else "default"
    return f"{tag}-{route.name}"


description = """
# Leave Request Tracker

A small FastAPI service where employees submit leave requests and managers
approve or reject them with an AI-written approval message.

## Features
- **JWT auth** — login, refresh, and logout with access + refresh tokens
- **Role-based access** — `employee` and `manager` roles
- **Leave requests** — employees create, managers approve/reject
- **AI approval message** — generated via an OpenAI-compatible provider, with
  an automatic template fallback if the provider fails

## Trying it out
1. A seed script runs on startup and creates test users.
2. Call `POST /api/v1/auth/login` to get a bearer token, then click
   **Authorize** and paste it in.
3. Exercise the endpoints via the docs below.

### Seed users
| Role     | Email                 | Password      |
|----------|-----------------------|---------------|
| Manager  | manager@example.com   | changeme123   |
| Employee | employee@example.com  | changeme123   |
"""

version = "v1"

log = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.ENVIRONMENT != "test":
        # Startup: wait for DB
        await wait_for_db()  # wait for postgres to accept connections
        await init_db()  # create sql tables
        await seed_users()

    redis_client = aioredis.from_url(
        settings.REDIS_URL,
        encoding="utf-8",
        decode_responses=True,
    )
    app.state.redis = RedisService(redis_client)
    yield
    await redis_client.aclose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    description=description,
    version=version,
    lifespan=lifespan,
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
    generate_unique_id_function=custom_generate_unique_id,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
)

register_all_error_handlers(app)

register_middleware(app)


app.include_router(auth_router, prefix=f"/api/{version}/auth", tags=["Auth"])
app.include_router(
    leave_request_router,
    prefix=f"/api/{version}/leave-requests",
    tags=["Leave Requests"],
)


@retry(stop=stop_after_delay(30), wait=wait_fixed(1))
async def wait_for_db():
    """Wait for database to be ready"""
    try:
        db_url = str(settings.DATABASE_URL).replace("+asyncpg", "")
        conn = await asyncpg.connect(db_url)
        await conn.close()
    except Exception as e:  # noqa: BLE001 — retry until DB is ready
        log.info("db_not_ready", error=str(e))


# Custom OpenAPI schema to override 422 validation error response
def custom_openapi():
    """
    Customize the OpenAPI schema to show our custom validation error format
    in Swagger docs instead of FastAPI's default format.
    """
    if app.openapi_schema:
        return app.openapi_schema

    from fastapi.openapi.utils import get_openapi

    # Generate the default OpenAPI schema
    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    # Define custom validation error schema
    custom_validation_error = {
        "type": "object",
        "properties": {
            "status": {
                "type": "string",
                "example": "error",
                "description": "Status of the response",
            },
            "message": {
                "type": "string",
                "example": "Validation error",
                "description": "Error message",
            },
            "errors": {
                "type": "array",
                "description": "List of validation errors",
                "items": {
                    "type": "object",
                    "properties": {
                        "field": {
                            "type": "string",
                            "example": "email",
                            "description": "Field that failed validation",
                        },
                        "message": {
                            "type": "string",
                            "example": "value is not a valid email address",
                            "description": "Validation error message",
                        },
                    },
                    "required": ["field", "message"],
                },
            },
        },
        "required": ["status", "message", "errors"],
    }

    # Override the HTTPValidationError schema
    if "components" not in openapi_schema:
        openapi_schema["components"] = {}
    if "schemas" not in openapi_schema["components"]:
        openapi_schema["components"]["schemas"] = {}

    openapi_schema["components"]["schemas"]["HTTPValidationError"] = (
        custom_validation_error
    )

    # Also remove the default ValidationError schema as it's no longer needed
    openapi_schema["components"]["schemas"].pop("ValidationError", None)

    # Cache the schema
    app.openapi_schema = openapi_schema
    return app.openapi_schema


# Override FastAPI's openapi method
app.openapi = custom_openapi  # type: ignore


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url=f"/api/{version}/docs")


@app.get(
    "/health",
    tags=["Health"],
    responses={
        200: {
            "description": "Service is healthy",
            "content": {"application/json": {"example": {"status": "ok"}}},
        }
    },
)
async def health_check():
    return {"status": "ok"}
