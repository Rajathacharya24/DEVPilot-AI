import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class DevPilotError(Exception):
    """Base application error with an HTTP status code."""

    status_code = 500

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ExternalServiceError(DevPilotError):
    """Raised when a downstream service cannot be reached or returns a bad response."""

    status_code = 502


class InvalidRepositoryUrlError(DevPilotError):
    """Raised when a repository URL is not a safe, well-formed GitHub URL."""

    status_code = 400


class InvalidRepositoryIdError(DevPilotError):
    """Raised when a repository identifier is not safe to use as a storage key."""

    status_code = 400


class InvalidBranchError(DevPilotError):
    """Raised when a branch name is invalid or does not exist."""

    status_code = 400


class RepositoryLimitExceededError(DevPilotError):
    """Raised when a repository exceeds configured ingestion limits."""

    status_code = 413


class RepositoryUnavailableError(DevPilotError):
    """Raised when a repository cannot be fetched (missing, private, or down)."""

    status_code = 422


class IngestionNotFoundError(DevPilotError):
    """Raised when no ingestion exists for a repository id."""

    status_code = 404


class IngestionConflictError(DevPilotError):
    """Raised when an ingestion is already running for a repository id."""

    status_code = 409


class UnauthorizedError(DevPilotError):
    """Raised when an internal API key is missing or invalid."""

    status_code = 401


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DevPilotError)
    async def handle_devpilot_error(
        request: Request, exception: DevPilotError
    ) -> JSONResponse:
        logger.warning("%s on %s: %s", type(exception).__name__, request.url.path, exception.message)
        return JSONResponse(
            status_code=exception.status_code,
            content={
                "error": type(exception).__name__,
                "message": exception.message,
                "path": request.url.path,
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(
        request: Request, exception: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled error on %s", request.url.path, exc_info=exception)
        return JSONResponse(
            status_code=500,
            content={
                "error": "InternalServerError",
                "message": "An unexpected error occurred",
                "path": request.url.path,
            },
        )
