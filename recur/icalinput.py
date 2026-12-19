"""Read the two iCalendar lines people usually paste:

    DTSTART;TZID=Europe/Paris:20261218T090000
    RRULE:FREQ=MONTHLY;BYDAY=-1FR

Strict on purpose: one rule line, at most one DTSTART line, no line folding,
nothing else. DTSTART may be a date, a floating time, UTC (Z) or TZID.
"""
import datetime as dt

from .errors import ParseError
from .zones import get_zone

MAX_BLOCK = 8192
_DIGITS = "0123456789"


def looks_like_block(text):
    return "\n" in text or text[:7].upper() == "DTSTART"


def parse_block(text):
    """Return (rule_text, dtstart). dtstart is None without a DTSTART line."""
    if len(text) > MAX_BLOCK:
        raise ParseError(f"input is longer than {MAX_BLOCK} characters")
    rule = start = None
    lines = [line[:-1] if line.endswith("\r") else line for line in text.split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    for line in lines:
        if line[:7].upper() == "DTSTART":
            if start is not None:
                raise _error("DTSTART appears more than once", line, 0)
            start = _dtstart(line)
        elif line[:6].upper() == "RRULE:" or line[:5].upper() == "FREQ=":
            if rule is not None:
                raise _error("only one RRULE line is supported", line, 0)
            rule = line
        else:
            raise _error("unsupported line; expected DTSTART or RRULE", line, 0)
    if rule is None:
        raise ParseError("no RRULE line found", hint="add RRULE:FREQ=DAILY, for example")
    return rule, start


def _error(message, line, position, hint=None):
    error = ParseError(message, position, hint)
    error.source = line          # so the caller can point at the right line
    return error


def _dtstart(line):
    head, colon, value = line.partition(":")
    if not colon:
        raise _error("DTSTART needs ':' before its value", line, 7,
                     "DTSTART:20261218T090000")
    at = len(head) + 1
    name, *params = head.split(";")
    if name.upper() != "DTSTART":
        raise _error("unknown line name", line, 0)
    seen = {}
    position = len(name) + 1
    for param in params:
        key, eq, val = param.partition("=")
        key = key.upper()
        if not eq or key not in ("TZID", "VALUE") or key in seen or not val:
            raise _error("DTSTART allows only one TZID= and one VALUE=", line, position)
        seen[key] = (val, position)
        position += len(param) + 1
    kind, where = seen.get("VALUE", ("DATE-TIME", at))
    kind = kind.upper()
    if kind not in ("DATE", "DATE-TIME"):
        raise _error("VALUE must be DATE or DATE-TIME", line, where)

    utc = value[-1:] in ("Z", "z")
    body = value[:-1] if utc else value
    shape_ok = (len(body) == 8 if kind == "DATE" else
                len(body) == 15 and body[8] in "Tt")
    digits = body[:8] + body[9:]
    if not shape_ok or any(c not in _DIGITS for c in digits) or (utc and kind == "DATE"):
        raise _error("DTSTART value is malformed", line, at,
                     "use YYYYMMDD with VALUE=DATE, else YYYYMMDDTHHMMSS[Z]")
    if "TZID" in seen and (utc or kind == "DATE"):
        raise _error("TZID cannot be combined with Z or VALUE=DATE", line,
                     seen["TZID"][1])
    try:
        day = dt.date(int(body[:4]), int(body[4:6]), int(body[6:8]))
        if kind == "DATE":
            return day
        moment = dt.datetime.combine(
            day, dt.time(int(body[9:11]), int(body[11:13]), int(body[13:15])))
    except ValueError:
        raise _error("DTSTART is not a real date or time", line, at) from None
    if utc:
        return moment.replace(tzinfo=get_zone("UTC"))
    if "TZID" in seen:
        return moment.replace(tzinfo=get_zone(seen["TZID"][0]))
    return moment
