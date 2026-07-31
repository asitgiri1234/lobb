"""Pydantic schemas — the request/response contract of the API.

Keeping these separate from the ORM models means the wire format can evolve
independently of the database layout, and database columns are never leaked
to clients by accident.
"""

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class BaseSchema(BaseModel):
    """Common base for all schemas."""

    model_config = ConfigDict(from_attributes=True)


class StatusResponse(BaseSchema):
    """Payload returned by the root endpoint."""

    status: str = Field(default="running", examples=["running"])


class HealthResponse(BaseSchema):
    """Payload returned by the health-check endpoint."""

    status: str = Field(examples=["ok"])
    version: str = Field(examples=["0.1.0"])
    environment: str = Field(examples=["development"])
    database: str = Field(
        description="Result of a live connectivity check.",
        examples=["connected"],
    )


class ShortenRequest(BaseSchema):
    """Body of ``POST /shorten``."""

    url: HttpUrl = Field(
        description="The absolute URL to shorten.",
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
