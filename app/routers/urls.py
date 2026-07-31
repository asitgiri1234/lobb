"""URL shortening and redirection endpoints."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app import crud
from app.config import settings
from app.database import get_db
from app.schemas import ShortenRequest, ShortenResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["urls"])


@router.post(
    "/shorten",
    response_model=ShortenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Shorten a URL",
    responses={
        422: {"description": "The supplied value is not a valid absolute URL."},
        503: {"description": "A unique short code could not be generated."},
    },
)
def shorten_url(
    payload: ShortenRequest,
    db: Session = Depends(get_db),
) -> ShortenResponse:
    """Store a URL and return the short code minted for it.

    Returns **201 Created** because each call creates a new link resource.
    """
    try:
        url = crud.create_short_url(db, original_url=str(payload.url))
    except crud.ShortCodeCollisionError:
        logger.error("Exhausted short code generation attempts.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Unable to generate a unique short code. Please try again.",
        ) from None

    return ShortenResponse(
        short_code=url.short_code,
        short_url=f"{settings.BASE_URL}/{url.short_code}",
    )


# NOTE: this is a catch-all on the root path, so it must be registered after
# every other GET route (``/``, ``/health``, ``/docs``). FastAPI matches in
# registration order, and app.main includes this router last.
@router.get(
    "/{short_code}",
    response_class=RedirectResponse,
    status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    summary="Redirect to the original URL",
    responses={
        307: {"description": "Redirect issued to the original URL."},
        404: {"description": "No link exists for this short code."},
    },
)
def redirect_to_original(
    short_code: str,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """Resolve a short code and redirect the client to the original URL."""
    url = crud.get_url_by_short_code(db, short_code)

    if url is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Short code not found.",
        )

    # 307 rather than 301: a permanent redirect is cached by the browser, so
    # later requests would never reach the server again. Keeping it temporary
    # means the link stays revocable and remains countable in a later phase.
    return RedirectResponse(
        url=url.original_url,
        status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    )
