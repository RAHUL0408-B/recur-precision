"""Time zone lookup and DST gap/overlap resolution.

Policy (RFC 5545 3.3.5): a local time that happens twice means the FIRST
occurrence; a local time that does not exist uses the UTC offset in force
BEFORE the gap (so 02:30 in a spring-forward gap shows as 03:30)."""
import datetime as dt
from functools import lru_cache

from .errors import ZoneError

try:
    from zoneinfo import ZoneInfo, available_timezones
except ImportError:  # pragma: no cover
    raise ImportError("recur needs Python 3.9+ (zoneinfo)")

UTC = dt.timezone.utc


@lru_cache(maxsize=1)
def _names():
    return available_timezones()


def get_zone(name):
    if not isinstance(name, str) or not name or len(name) > 64:
        raise ZoneError(f"invalid time zone name {ascii(name)[:40]}")
    if name.upper() == "UTC" or name == "Z":
        return UTC
    if name not in _names():
        raise ZoneError(
            f"unknown time zone {ascii(name)}. If it is a valid IANA name, "
            "install the 'tzdata' package")
    return ZoneInfo(name)


def resolve_local(naive, tz):
    """Attach `tz` to a naive wall-clock time using the RFC policy."""
    aware = naive.replace(tzinfo=tz, fold=0)
    return aware.astimezone(UTC).astimezone(tz)


def instant(value):
    """UTC instant of an aware datetime. Comparing two datetimes of the SAME
    zone ignores `fold` in Python, so the second 01:30 of a DST overlap would
    look equal to the first; comparing UTC instants does not."""
    if isinstance(value, dt.datetime) and value.tzinfo is not None:
        return value.astimezone(UTC)
    return value
