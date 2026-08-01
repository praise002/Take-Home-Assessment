from typing import Any

from src.auth.schemas import (
    ACCESS_TOKEN_EXAMPLE,
    FAILURE_EXAMPLE,
    REFRESH_TOKEN_EXAMPLE,
    SUCCESS_EXAMPLE,
)

VALIDATION_ERROR = {
    "status": "error",
    "message": "Validation error",
    "errors": [
        {"field": "email", "message": "value is not a valid email address"},
    ],
}


LOGIN_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "content": {
            "application/json": {
                "example": {
                    "status": SUCCESS_EXAMPLE,
                    "message": "Login successful",
                    "access_token": ACCESS_TOKEN_EXAMPLE,
                    "refresh_token": REFRESH_TOKEN_EXAMPLE,
                    "token_type": "bearer",
                }
            }
        }
    },
    401: {
        "content": {
            "application/json": {
                "example": {
                    "status": FAILURE_EXAMPLE,
                    "message": "Invalid email or password",
                    "err_code": "invalid_email_or_password",
                }
            }
        }
    },
    403: {
        "content": {
            "application/json": {
                "examples": {
                    "user_not_active": {
                        "value": {
                            "status": FAILURE_EXAMPLE,
                            "message": "Your account has been disabled. Please contact support",
                            "err_code": "user_not_active",
                        }
                    },
                }
            }
        }
    },
    422: {"content": {"application/json": {"example": VALIDATION_ERROR}}},
}

REFRESH_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "content": {
            "application/json": {
                "example": {
                    "status": SUCCESS_EXAMPLE,
                    "message": "Login successful",
                    "access_token": ACCESS_TOKEN_EXAMPLE,
                    "refresh_token": REFRESH_TOKEN_EXAMPLE,
                    "token_type": "bearer",
                }
            }
        }
    },
    401: {
        "content": {
            "application/json": {
                "examples": {
                    "invalid_token": {
                        "value": {
                            "status": FAILURE_EXAMPLE,
                            "message": "Invalid token or token expired",
                            "err_code": "invalid_token",
                        }
                    },
                    "not_authenticated": {
                        "value": {
                            "status": FAILURE_EXAMPLE,
                            "message": "Not authenticated",
                            "err_code": "unauthorized",
                        }
                    },
                    "refresh_token_required": {
                        "value": {
                            "status": FAILURE_EXAMPLE,
                            "message": "Please provide a valid refresh token",
                            "err_code": "refresh_token_required",
                        }
                    },
                }
            }
        }
    },
    422: {"content": {"application/json": {"example": VALIDATION_ERROR}}},
}

LOGOUT_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "content": {
            "application/json": {
                "example": {
                    "status": SUCCESS_EXAMPLE,
                    "message": "Logged out successfully",
                }
            }
        }
    },
    401: {
        "content": {
            "application/json": {
                "examples": {
                    "refresh_token_required": {
                        "value": {
                            "status": FAILURE_EXAMPLE,
                            "message": "Please provide a valid refresh token",
                            "err_code": "refresh_token_required",
                        }
                    },
                    "not_authenticated": {
                        "value": {
                            "status": FAILURE_EXAMPLE,
                            "message": "Not authenticated",
                            "err_code": "unauthorized",
                        }
                    },
                }
            }
        }
    },
    422: {"content": {"application/json": {"example": VALIDATION_ERROR}}},
}

LOGOUT_ALL_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "content": {
            "application/json": {
                "example": {
                    "status": SUCCESS_EXAMPLE,
                    "message": "Logged out of all devices successfully",
                }
            }
        }
    },
    401: {
        "content": {
            "application/json": {
                "examples": {
                    "not_authenticated": {
                        "value": {
                            "status": FAILURE_EXAMPLE,
                            "message": "Not authenticated",
                            "err_code": "unauthorized",
                        }
                    },
                    "invalid_token": {
                        "value": {
                            "status": FAILURE_EXAMPLE,
                            "message": "Invalid token or token expired",
                            "err_code": "invalid_token",
                        }
                    },
                    "access_token_required": {
                        "value": {
                            "status": FAILURE_EXAMPLE,
                            "message": "Please provide a valid access token",
                            "err_code": "access_token_required",
                        }
                    },
                }
            }
        }
    },
    403: {
        "content": {
            "application/json": {
                "examples": {
                    "user_not_active": {
                        "value": {
                            "status": FAILURE_EXAMPLE,
                            "message": "Your account has been disabled. Please contact support",
                            "err_code": "user_not_active",
                        }
                    },
                }
            }
        }
    },
    422: {"content": {"application/json": {"example": VALIDATION_ERROR}}},
}
