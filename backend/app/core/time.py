"""UTC time helpers.

All datetimes persisted in the database are naive UTC values. SQLite drops
timezone information, so normalising at the boundary keeps comparisons safe on
both SQLite and PostgreSQL.
"""

from __future__ import annotations

from datetime import datetime, timezone


def utcnow() -> datetime:
    """Current UTC time as a naive datetime (database representation)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def ensure_utc_naive(value: datetime) -> datetime:
    """Normalise an aware or naive datetime to naive UTC."""
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def to_iso(value: datetime | None) -> str | None:
    """Serialise a datetime as ISO-8601 with an explicit UTC marker."""
    if value is None:
        return None
    return ensure_utc_naive(value).isoformat() + "Z"
