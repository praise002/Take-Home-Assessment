import uuid
from datetime import datetime, timedelta, timezone

import jwt

from src.auth.config import auth_settings
from src.core.custom_logging import get_logger

log = get_logger(__name__)


def _build_token(
    token_type: str,
    user_data: dict,
    expiry: timedelta,
    extra_claims: dict | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "token_type": token_type,
        "exp": now + expiry,
        "iat": now,
        "jti": str(uuid.uuid4()),
        "user": user_data,
    }
    if extra_claims:
        payload.update(extra_claims)

    return jwt.encode(
        payload=payload,
        key=auth_settings.AUTH_JWT_SECRET,
        algorithm=auth_settings.AUTH_JWT_ALGORITHM,
    )


def create_access_token(user_data: dict, expires_delta: timedelta | None = None) -> str:
    expiry = expires_delta or timedelta(minutes=auth_settings.AUTH_JWT_EXP_MINUTES)
    return _build_token("access", user_data, expiry)


def create_refresh_token(
    user_data: dict, expires_delta: timedelta | None = None
) -> str:
    expiry = expires_delta or timedelta(days=auth_settings.AUTH_REFRESH_TOKEN_EXP_DAYS)
    return _build_token("refresh", user_data, expiry)


def decode_token(token: str) -> dict | None:
    """Decodes and verifies signature/expiry only. Callers are responsible
    for checking token_type matches what the endpoint expects"""
    try:
        return jwt.decode(
            jwt=token,
            key=auth_settings.AUTH_JWT_SECRET,
            algorithms=[auth_settings.AUTH_JWT_ALGORITHM],
        )
    except jwt.PyJWTError as e:
        log.warning("token_decode_failed", exc_info=e)
        return None
