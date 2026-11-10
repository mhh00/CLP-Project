"""Canonical UTC timestamps and Bahrain-local display formatting."""

from datetime import datetime, timedelta, timezone


UTC = timezone.utc

# Bahrain uses UTC+03:00 year-round. A fixed offset avoids depending on the
# operating system's timezone database inside the minimal Alpine container.
BAHRAIN_TIMEZONE = timezone(
    timedelta(hours=3),
    name="Asia/Bahrain"
)


def as_utc_datetime(value):
    """Return a datetime as UTC; SQLite-naive values are stored as UTC."""
    if value is None:
        return None

    if value.tzinfo is None or value.utcoffset() is None:
        return value.replace(tzinfo=UTC)

    return value.astimezone(UTC)


def to_bahrain_time(value):
    """Convert a stored UTC datetime to Bahrain local time."""
    utc_value = as_utc_datetime(value)

    if utc_value is None:
        return None

    return utc_value.astimezone(BAHRAIN_TIMEZONE)


def format_bahrain_datetime(
    value,
    format_string="%d %b %Y, %H:%M"
):
    """Format a datetime for people viewing the helpdesk in Bahrain."""
    local_value = to_bahrain_time(value)

    if local_value is None:
        return None

    return local_value.strftime(format_string)


def serialize_utc_datetime(value):
    """Serialize a datetime as an unambiguous ISO-8601 UTC value."""
    utc_value = as_utc_datetime(value)

    if utc_value is None:
        return None

    return utc_value.isoformat().replace("+00:00", "Z")
