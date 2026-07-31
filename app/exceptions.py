"""Domain exceptions and the global handlers that turn them into responses.

Business code raises plain Python exceptions that carry no HTTP knowledge;
the handlers registered here are the single place where an exception is
translated into a status code and a JSON body. That keeps the routers free of
error plumbing and guarantees every failure leaves the app in the same shape:
``{"detail": "<message>"}``.
"""

import logging

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.constants import (
    ERROR_DATABASE_UNAVAILABLE,
    ERROR_INTERNAL,
    ERROR_SHORT_CODE_EXHAUSTED,
    ERROR_SHORT_CODE_NOT_FOUND,
)

logger = logging.getLogger(__name__)


# --- Domain exceptions -----------------------------------------------------


class URLShortenerError(Exception):
    """Base class for every error this application raises deliberately."""

    status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR
    detail: str = ERROR_INTERNAL

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or type(self).detail
        super().__init__(self.detail)


class ShortCodeNotFoundError(URLShortenerError):
    """Raised when a short code does not resolve to a stored URL."""

    status_code = status.HTTP_404_NOT_FOUND
    detail = ERROR_SHORT_CODE_NOT_FOUND


class ShortCodeCollisionError(URLShortenerError):
    """Raised when no unique short code could be generated within the retry budget."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    detail = ERROR_SHORT_CODE_EXHAUSTED


# --- Handlers --------------------------------------------------------------


async def url_shortener_error_handler(
    request: Request, exc: URLShortenerError
) -> JSONResponse:
    """Render a known domain error using the status code it declares."""
    # Expected, handled conditions: log at INFO and without a traceback, so
    # genuine faults stay visible in the logs instead of drowning in 404s.
    logger.info("%s on %s: %s", type(exc).__name__, request.url.path, exc.detail)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


async def database_error_handler(
    request: Request, exc: SQLAlchemyError
) -> JSONResponse:
    """Convert any unhandled database failure into a 503.

    The driver's message can quote SQL and column names, so it is logged for
    operators but never echoed to the client.
    """
    logger.error("Database error on %s", request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"detail": ERROR_DATABASE_UNAVAILABLE},
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Last-resort handler so an unexpected fault never leaks a stack trace."""
    logger.critical("Unhandled error on %s", request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": ERROR_INTERNAL},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach the handlers above to the application.

    Order matters only in that the most specific type wins; Starlette selects
    a handler by walking the exception's MRO.
    """
    app.add_exception_handler(URLShortenerError, url_shortener_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(SQLAlchemyError, database_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_error_handler)
