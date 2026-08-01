class GlobError(Exception):
    """Base class for all errors.

    Subclasses define `message` and `error_code` as class attributes.
    Optionally override the message at instantiation::

        raise NotFound("Tenant config not found")
    """

    message = "An error occurred"
    error_code = "internal_error"

    def __init__(self, message: str = ""):
        self.message = message or self.__class__.message
        super().__init__(self.message)


class UnprocessableEntity(GlobError):
    message = "The request could not be processed due to validation errors"
    error_code = "unprocessable_entity"


class InsufficientPermission(GlobError):
    message = "You do not have sufficient permissions to perform this action"
    error_code = "insufficient_permission"


class NotFound(GlobError):
    message = "Resource not found"
    error_code = "not_found"
