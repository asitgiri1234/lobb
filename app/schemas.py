"""Pydantic schemas — the request/response contract of the API.

Keeping these separate from the ORM models means the wire format can evolve
independently of the database layout, and database columns are never leaked
to clients by accident.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, UrlConstraints

from app.constants import MAX_URL_LENGTH

# An absolute http(s) URL that is guaranteed to fit the ``urls.original_url``
# column. Pydantic's stock HttpUrl allows up to 2083 characters, which is
# wider than the column, so the limit is restated here against the shared
# constant: an over-long URL is now rejected with a 422 at the edge instead
# of failing mid-INSERT.
ShortenableUrl = Annotated[
    HttpUrl,
    UrlConstraints(max_length=MAX_URL_LENGTH, allowed_schemes=["http", "https"]),
]


class BaseSchema(BaseModel):
    """Common base for all schemas."""

    model_config = ConfigDict(from_attributes=True)


class ErrorResponse(BaseSchema):
    """The shape every error in this API returns.

    Declaring it as a real model means the failure cases show up in the
    OpenAPI schema and Swagger UI, rather than clients discovering them by
    trial and error.
    """

    detail: str = Field(
        description="Human-readable description of what went wrong.",
        examples=["Short code not found."],
    )


class StatusResponse(BaseSchema):
    """Payload returned by the root endpoint."""

    status: str = Field(
        default="running",
        description="Liveness indicator for the service.",
        examples=["running"],
    )


class HealthResponse(BaseSchema):
    """Payload returned by the health-check endpoint."""

    status: str = Field(
        description="Overall service status.",
        examples=["ok"],
    )
    version: str = Field(
        description="Running application version.",
        examples=["0.1.0"],
    )
    environment: str = Field(
        description="Deployment environment name.",
        examples=["development"],
    )
    database: str = Field(
        description="Result of a live connectivity check.",
        examples=["connected"],
    )


class ShortenRequest(BaseSchema):
    """Body of ``POST /shorten``."""

    # Merged with BaseSchema's config by Pydantic, so only the addition is
    # restated here. extra="forbid" rejects unrecognised keys outright: a
    # client that sends {"urls": ...} or a misspelled field is told so,
    # instead of having it silently dropped.
    model_config = ConfigDict(extra="forbid")

    url: ShortenableUrl = Field(
        description=(
            "The absolute URL to shorten. Must use the http or https scheme "
            f"and be at most {MAX_URL_LENGTH} characters."
        ),
        examples=["https://example.com"],
    )


class ShortenResponse(BaseSchema):
    """Body returned by ``POST /shorten``."""

    short_code: str = Field(
        description="The generated code identifying this link.",
        examples=["abc123"],
    )
    short_url: str = Field(
        description="The full shortened URL clients should share.",
        examples=["http://localhost:8000/abc123"],
    )
