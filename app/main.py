"""Application entrypoint — builds and configures the FastAPI app."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import check_database_connection
from app.exceptions import register_exception_handlers
from app.routers import health, urls

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

# Descriptions for the groups the endpoints are filed under in /docs. The tag
# names must match the ones declared on each APIRouter.
TAGS_METADATA: list[dict[str, str]] = [
    {
        "name": "health",
        "description": "Liveness and readiness probes for monitoring.",
    },
    {
        "name": "urls",
        "description": "Create short links and resolve them back to their originals.",
    },
]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Run startup and shutdown work.

    The database is probed once at boot so a misconfigured connection shows
    up immediately in the logs instead of on the first real request.
    """
    logger.info(
        "Starting %s v%s (%s)",
        settings.PROJECT_NAME,
        settings.VERSION,
        settings.ENVIRONMENT,
    )
    check_database_connection()
    yield
    logger.info("Shutting down %s", settings.PROJECT_NAME)


def create_app() -> FastAPI:
    """Application factory.

    Building the app inside a function (rather than at import time) keeps it
    easy to spin up isolated instances in tests with overridden settings.
    """
    application = FastAPI(
        title=settings.PROJECT_NAME,
        description=settings.PROJECT_DESCRIPTION,
        version=settings.VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        openapi_tags=TAGS_METADATA,
        lifespan=lifespan,
    )

    register_exception_handlers(application)

    # allow_credentials must stay False while origins is "*": the CORS spec
    # forbids that combination, and browsers reject the response outright.
    # To support credentialed requests, list explicit origins instead.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health.router)
    application.include_router(urls.router)

    return application


app = create_app()
