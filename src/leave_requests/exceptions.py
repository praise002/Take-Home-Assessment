from src.core.exceptions import GlobError


class LeaveRequestNotFound(GlobError):
    """Request does not exist, or the caller is not allowed to see it.

    Returned as 404 in both cases so the endpoint never leaks whether a
    request exists that the caller cannot access."""

    message = "Leave request not found"
    error_code = "leave_request_not_found"


class LeaveRequestAlreadyReviewed(GlobError):
    """A request that is no longer `pending` cannot be reviewed again."""

    message = "This leave request has already been reviewed"
    error_code = "leave_request_already_reviewed"
