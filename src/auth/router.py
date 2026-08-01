from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth import schema_examples as docs
from src.auth.dependencies import (
    get_auth_service,
    get_current_user,
    get_refresh_token_data,
)
from src.auth.schemas import (
    LoginRequest,
    MessageResponse,
    TokenPairResponse,
)
from src.auth.service import AuthService
from src.db.database import get_session
from src.db.models import User

router = APIRouter()


@router.post("/login", response_model=TokenPairResponse, responses=docs.LOGIN_RESPONSES)
async def login(
    request: Request,
    data: LoginRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenPairResponse:
    return await service.login(data, session)


@router.post(
    "/refresh", response_model=TokenPairResponse, responses=docs.REFRESH_RESPONSES
)
async def refresh(
    token_data: Annotated[dict, Depends(get_refresh_token_data)],
    session: Annotated[AsyncSession, Depends(get_session)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenPairResponse:
    return await service.refresh(token_data, session)


@router.post("/logout", response_model=MessageResponse, responses=docs.LOGOUT_RESPONSES)
async def logout(
    token_data: Annotated[dict, Depends(get_refresh_token_data)],
    session: Annotated[AsyncSession, Depends(get_session)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    return await service.logout(token_data, session)


@router.post(
    "/logout-all", response_model=MessageResponse, responses=docs.LOGOUT_ALL_RESPONSES
)
async def logout_all(
    current_user: Annotated[User, Depends(get_current_user)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> MessageResponse:
    return await service.logout_all(current_user)
