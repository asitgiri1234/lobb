"""Database access layer.

Routers stay thin by delegating all persistence work to these functions,
which keeps SQL concerns out of the HTTP layer and makes them easy to unit
test against a session.
"""

import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.exceptions import ShortCodeCollisionError
from app.models import URL
from app.utils import generate_short_code

logger = logging.getLogger(__name__)


def get_url_by_short_code(db: Session, short_code: str) -> URL | None:
    """Return the URL row for ``short_code``, or ``None`` if there is none."""
    return db.scalar(select(URL).where(URL.short_code == short_code))


def create_short_url(db: Session, original_url: str) -> URL:
    """Persist ``original_url`` under a freshly generated unique short code.

    Uniqueness is settled by the database, not by a pre-flight SELECT: we
    insert and let the unique constraint reject a duplicate. A check-then-
    insert would leave a race window in which two concurrent requests both
    see a code as free and one of them fails anyway.
    """
    for attempt in range(1, settings.SHORT_CODE_MAX_ATTEMPTS + 1):
        url = URL(
            original_url=original_url,
            short_code=generate_short_code(settings.SHORT_CODE_LENGTH),
        )
        db.add(url)

        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            logger.warning("Short code collision on attempt %d; retrying.", attempt)
            continue

        db.refresh(url)
        return url

    # Exhausting the retry budget is effectively impossible at any realistic
    # row count, so treat it as a service fault rather than a client error.
    logger.error(
        "Exhausted %d short code generation attempts.",
        settings.SHORT_CODE_MAX_ATTEMPTS,
    )
    raise ShortCodeCollisionError()
