"""URL shortening endpoints."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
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
