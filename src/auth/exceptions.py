from src.core.exceptions import GlobError


class NotAuthenticated(GlobError):
    """No credentials provided at all."""

    message = "Not authenticated"
    error_code = "unauthorized"


class InvalidToken(GlobError):
    """Token signature invalid, malformed, or expired."""

    message = "Invalid token or token expired"
    error_code = "invalid_token"


class AccessTokenRequired(GlobError):
    """A refresh token was provided where an access token is required."""

    message = "Please provide a valid access token"
    error_code = "access_token_required"


class RefreshTokenRequired(GlobError):
    """An access token was provided where a refresh token is required."""

    message = "Please provide a valid refresh token"
    error_code = "refresh_token_required"


class UserAlreadyExists(GlobError):
    """Email already registered (verified or pending) — duplicate on signup."""

    message = "An account with this email already exists"
    error_code = "user_exists"


class InvalidCredentials(GlobError):
    """Wrong email or password at login. Deliberately the same error for
    both cases — never reveal which one was wrong."""

    message = "Invalid email or password"
    error_code = "invalid_email_or_password"


class UserNotActive(GlobError):
    """User exists and is verified, but status is disabaled."""

    message = "Your account has been disabled. Please contact support"
    error_code = "user_not_active"
