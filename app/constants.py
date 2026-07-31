"""Shared constants and canonical error messages.

Error strings live here rather than being written inline at each raise site,
so the same failure always produces the same wording no matter where it is
raised from, and the full set of client-visible messages can be reviewed in
one place.
"""

# --- Column sizes ----------------------------------------------------------
# These are imported by both the ORM model and the request schemas so the two
# can never drift apart. Changing either value requires a new Alembic
# migration to widen the corresponding column.
MAX_URL_LENGTH: int = 2048
MAX_SHORT_CODE_LENGTH: int = 16

# --- Client-facing error messages -----------------------------------------
ERROR_SHORT_CODE_NOT_FOUND: str = "Short code not found."
ERROR_SHORT_CODE_EXHAUSTED: str = (
    "Unable to generate a unique short code. Please try again."
)
ERROR_DATABASE_UNAVAILABLE: str = (
    "The service is temporarily unable to reach its database. Please try again."
)
ERROR_INTERNAL: str = "An unexpected internal error occurred."
