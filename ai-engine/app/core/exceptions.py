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
