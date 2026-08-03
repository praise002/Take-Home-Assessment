from typing import Any

from src.auth.schema_examples import VALIDATION_ERROR
from src.auth.schemas import SUCCESS_EXAMPLE

STATUS_SUCCESS = SUCCESS_EXAMPLE

NOT_AUTHENTICATED_401 = {
    "content": {
        "application/json": {
            "examples": {
                "not_authenticated": {
                    "value": {
                        "status": "failure",
                        "message": "Not authenticated",
                        "err_code": "unauthorized",
                    }
                },
                "invalid_token": {
                    "value": {
                        "status": "failure",
                        "message": "Invalid token or token expired",
                        "err_code": "invalid_token",
                    }
                },
            }
        }
    }
}

FORBIDDEN_403 = {
    "content": {
        "application/json": {
            "examples": {
                "insufficient_permission": {
                    "value": {
                        "status": "failure",
                        "message": "You do not have sufficient permissions to perform this action",
                        "err_code": "insufficient_permission",
                    }
                },
                "user_not_active": {
                    "value": {
                        "status": "failure",
                        "message": "Your account has been disabled. Please contact support",
                        "err_code": "user_not_active",
                    }
                },
            }
        }
    }
}

NOT_FOUND_404 = {
    "content": {
        "application/json": {
            "example": {
                "status": "failure",
                "message": "Leave request not found",
                "err_code": "leave_request_not_found",
            }
        }
    }
}

ALREADY_REVIEWED_409 = {
    "content": {
        "application/json": {
            "example": {
                "status": "failure",
                "message": "This leave request has already been reviewed",
                "err_code": "leave_request_already_reviewed",
            }
        }
    }
}

PENDING_EXAMPLE = {
    "id": 1,
    "employee_id": 2,
    "employee_name": "Amaka Obi",
    "start_date": "2026-08-10",
    "end_date": "2026-08-12",
    "reason": "Family event",
    "status": "pending",
    "approval_message": "null",
    "message_source": "null",
    "reviewed_by": "null",
    "created_at": "2026-08-01T09:15:00Z",
}

APPROVED_EXAMPLE = {
    "id": 1,
    "employee_id": 2,
    "employee_name": "Amaka Obi",
    "start_date": "2026-08-10",
    "end_date": "2026-08-12",
    "reason": "Family event",
    "status": "approved",
    "approval_message": (
        "Great news, Amaka! Your leave from Aug 10-12 has been approved. "
        "Enjoy your time off!"
    ),
    "message_source": "ai",
    "reviewed_by": 3,
    "created_at": "2026-08-01T09:15:00Z",
}

CREATE_RESPONSES: dict[int | str, dict[str, Any]] = {
    201: {
        "content": {
            "application/json": {
                "example": {
                    "status": STATUS_SUCCESS,
                    "message": "Leave request created successfully",
                    "data": PENDING_EXAMPLE,
                }
            }
        }
    },
    401: NOT_AUTHENTICATED_401,
    403: FORBIDDEN_403,
    422: {"content": {"application/json": {"example": VALIDATION_ERROR}}},
}

LIST_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "content": {
            "application/json": {
                "example": {
                    "status": STATUS_SUCCESS,
                    "message": "Leave requests retrieved successfully",
                    "data": [PENDING_EXAMPLE],
                }
            }
        }
    },
    401: NOT_AUTHENTICATED_401,
}

GET_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "content": {
            "application/json": {
                "example": {
                    "status": STATUS_SUCCESS,
                    "message": "Leave request retrieved successfully",
                    "data": PENDING_EXAMPLE,
                }
            }
        }
    },
    401: NOT_AUTHENTICATED_401,
    404: NOT_FOUND_404,
}

UPDATE_STATUS_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "content": {
            "application/json": {
                "example": {
                    "status": STATUS_SUCCESS,
                    "message": "Leave request status updated successfully",
                    "data": APPROVED_EXAMPLE,
                }
            }
        }
    },
    401: NOT_AUTHENTICATED_401,
    403: FORBIDDEN_403,
    404: NOT_FOUND_404,
    409: ALREADY_REVIEWED_409,
    422: {"content": {"application/json": {"example": VALIDATION_ERROR}}},
}
