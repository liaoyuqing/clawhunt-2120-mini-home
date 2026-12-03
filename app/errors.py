"""Domain errors mapped to HTTP responses."""
from __future__ import annotations


class AppError(Exception):
    """Base class for application errors carrying an HTTP status and code."""

    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, *, code: str | None = None, status_code: int | None = None):
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code


class ValidationAppError(AppError):
    status_code = 422
    code = "validation_error"


class LimitExceeded(AppError):
    """Raised when an enabled-slot limit would be exceeded (HTTP 422)."""

    status_code = 422
    code = "entry_limit_exceeded"


class TargetPathNotAllowed(ValidationAppError):
    code = "target_path_not_allowed"


class WindowInvalid(ValidationAppError):
    code = "time_window_invalid"


class NotFound(AppError):
    status_code = 404
    code = "not_found"
