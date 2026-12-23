"""Domain exception hierarchy and FastAPI exception handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class SupplySyncError(Exception):
    """Base application exception for all SupplySync domain errors."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    error_code: str = "supplysync_error"

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        error_code: str | None = None,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        if error_code is not None:
            self.error_code = error_code
        self.details = details


class NotFoundError(SupplySyncError):
    status_code = status.HTTP_404_NOT_FOUND
    error_code = "not_found"


class ConflictError(SupplySyncError):
    status_code = status.HTTP_409_CONFLICT
    error_code = "conflict"


class AuthenticationError(SupplySyncError):
    status_code = status.HTTP_401_UNAUTHORIZED
    error_code = "authentication_failed"


class AuthorizationError(SupplySyncError):
    status_code = status.HTTP_403_FORBIDDEN
    error_code = "forbidden"


class ValidationDomainError(SupplySyncError):
    status_code = (
        status.HTTP_422_UNPROCESSABLE_CONTENT
        if "HTTP_422_UNPROCESSABLE_CONTENT" in dir(status)
        else status.HTTP_422_UNPROCESSABLE_ENTITY
    )
    error_code = "domain_validation_error"


class RateLimitExceededError(SupplySyncError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    error_code = "rate_limit_exceeded"


def register_exception_handlers(app: FastAPI) -> None:
    """Attach consistent JSON exception handlers to the FastAPI application."""

    @app.exception_handler(SupplySyncError)
    async def handle_domain_error(request: Request, exc: SupplySyncError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.error_code,
                    "message": exc.message,
                    "details": exc.details,
                    "path": request.url.path,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": "request_validation_error",
                    "message": "Request validation failed",
                    "details": exc.errors(),
                    "path": request.url.path,
                }
            },
        )
