"""URL shortening and redirection endpoints."""

from fastapi import APIRouter, Depends, Path, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app import crud
from app.config import settings
from app.constants import MAX_SHORT_CODE_LENGTH
from app.database import get_db
from app.exceptions import ShortCodeNotFoundError
from app.schemas import ErrorResponse, ShortenRequest, ShortenResponse

router = APIRouter(tags=["urls"])


@router.post(
    "/shorten",
    response_model=ShortenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Shorten a URL",
    description=(
        "Stores an absolute http(s) URL and returns a newly generated short "
        "code for it, together with the full short URL clients should share.\n\n"
        "Each call creates a new link: shortening the same URL twice yields "
        "two different codes."
    ),
    response_description="The short code that was created.",
    responses={
        422: {
            "model": ErrorResponse,
            "description": "The body is malformed, or `url` is not a valid absolute http(s) URL.",
        },
        503: {
            "model": ErrorResponse,
            "description": (
                "A unique short code could not be generated, or the "
                "database is unreachable."
            ),
        },
    },
)
def shorten_url(
    payload: ShortenRequest,
    db: Session = Depends(get_db),
) -> ShortenResponse:
    """Create a short link for the supplied URL.

    Returns **201 Created** because a new link resource is created. Failures
    raised below this point are turned into responses by the handlers in
    ``app.exceptions``, so no error plumbing is needed here.
    """
    url = crud.create_short_url(db, original_url=str(payload.url))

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
    description=(
        "Resolves a short code and redirects the caller to the URL it was "
        "created for.\n\n"
        "A **307 Temporary Redirect** is used rather than a 301 so that "
        "browsers do not cache the mapping: the link stays revocable and "
        "every visit continues to reach the service."
    ),
    response_description="Redirect to the original URL via the `Location` header.",
    responses={
        307: {"description": "Redirect issued to the original URL."},
        404: {
            "model": ErrorResponse,
            "description": "No link exists for this short code.",
        },
        503: {
            "model": ErrorResponse,
            "description": "The database is unreachable.",
        },
    },
)
def redirect_to_original(
    short_code: str = Path(
        description="The short code to resolve.",
        examples=["abc123"],
    ),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """Resolve a short code and redirect the client to the original URL."""
    # A code longer than the column can hold cannot possibly match a row, so
    # answer without a round trip. This is a shortcut, not a format check:
    # anything unmatched still returns 404, never a validation error.
    if len(short_code) > MAX_SHORT_CODE_LENGTH:
        raise ShortCodeNotFoundError()

    url = crud.get_url_by_short_code(db, short_code)

    if url is None:
        raise ShortCodeNotFoundError()

    return RedirectResponse(
        url=url.original_url,
        status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    )
