"""SQLAlchemy ORM models."""

from datetime import datetime

from sqlalchemy import DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.constants import MAX_SHORT_CODE_LENGTH, MAX_URL_LENGTH
from app.database import Base

__all__ = ["Base", "TimestampMixin", "URL"]


class TimestampMixin:
    """Adds database-managed ``created_at`` / ``updated_at`` columns.

    The defaults are evaluated by PostgreSQL (``now()``) rather than by
    Python, so timestamps stay correct regardless of the app server's clock.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class URL(Base):
    """A shortened URL and the original address it points to."""

    __tablename__ = "urls"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Length comes from app.constants so the request schema validates against
    # exactly the size this column can hold.
    original_url: Mapped[str] = mapped_column(String(MAX_URL_LENGTH), nullable=False)

    # Unique + indexed: the uniqueness is enforced by PostgreSQL rather than
    # by application logic, and the index is what makes lookup by code fast.
    short_code: Mapped[str] = mapped_column(
        String(MAX_SHORT_CODE_LENGTH),
        unique=True,
        index=True,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging helper
        return f"<URL id={self.id} short_code={self.short_code!r}>"
