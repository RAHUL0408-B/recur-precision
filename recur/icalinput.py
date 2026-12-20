"""Read the iCalendar lines people paste from a calendar:

    DTSTART;TZID=Europe/Paris:20261218T090000
    RRULE:FREQ=MONTHLY;BYDAY=-1FR
    EXDATE;TZID=Europe/Paris:20261225T090000,20270129T090000

Strict on purpose: one rule line, at most one DTSTART line, any number of
EXDATE and RDATE lines, nothing else. Folded lines (RFC 5545 3.1: a line
break followed by one space or tab) are joined first. Values may be a date, a
floating time, UTC (Z) or TZID. RDATE periods are not supported.
"""
import datetime as dt
from typing import NamedTuple, Optional, Union

from .errors import ParseError
from .zones import get_zone

MAX_BLOCK = 8192
_DIGITS = "0123456789"


class Event(NamedTuple):
    rule: str
    start: Optional[Union[dt.date, dt.datetime]]
    rdates: tuple = ()
    exdates: tuple = ()


def looks_like_block(text):
    return "\n" in text or text[:7].upper() == "DTSTART"


def parse_block(text):
    """Return (rule_text, dtstart). dtstart is None without a DTSTART line.
    Input with EXDATE or RDATE needs parse_event(), so nothing is dropped."""
    event = parse_event(text)
    if event.rdates or event.exdates:
        raise ParseError("this input has EXDATE or RDATE lines",
                         hint="use parse_event() and RuleSet")
    return event.rule, event.start


def parse_event(text):
    """Return an Event(rule, start, rdates, exdates)."""
    if len(text) > MAX_BLOCK:
        raise ParseError(f"input is longer than {MAX_BLOCK} characters")
    rule = start = None
    dates = {"RDATE": [], "EXDATE": []}
    lines = []
    for line in text.split("\n"):
        line = line[:-1] if line.endswith("\r") else line
        if line[:1] in (" ", "\t") and lines:
            lines[-1] += line[1:]          # a folded line
        else:
            lines.append(line)
    while lines and lines[-1] == "":
        lines.pop()
    for line in lines:
        upper = line[:7].upper()
        name = "EXDATE" if upper.startswith("EXDATE") else \
            "RDATE" if upper.startswith("RDATE") else None
        if upper == "DTSTART":
            if start is not None:
                raise _error("DTSTART appears more than once", line, 0)
            start = _values(line, "DTSTART")[0]
        elif name:
            dates[name].extend(_values(line, name))
        elif upper.startswith("RRULE:") or upper.startswith("FREQ="):
            if rule is not None:
                raise _error("only one RRULE line is supported", line, 0)
            rule = line
        else:
            raise _error("unsupported line; expected DTSTART, RRULE, EXDATE "
                         "or RDATE", line, 0)
    if rule is None:
        raise ParseError("no RRULE line found", hint="add RRULE:FREQ=DAILY, for example")
    return Event(rule, start, tuple(dates["RDATE"]), tuple(dates["EXDATE"]))


def _error(message, line, position, hint=None):
    error = ParseError(message, position, hint)
    error.source = line          # so the caller can point at the right line
    return error


def _values(line, expected):
    """The values of a DTSTART, EXDATE or RDATE line (DTSTART has one)."""
    head, colon, body = line.partition(":")
    if not colon:
        raise _error(f"{expected} needs ':' before its value", line, len(head),
                     f"{expected}:20261218T090000")
    name, *params = head.split(";")
    if name.upper() != expected:
        raise _error("unknown line name", line, 0)
    seen = {}
    position = len(name) + 1
    for param in params:
        key, eq, val = param.partition("=")
        key = key.upper()
        if not eq or key not in ("TZID", "VALUE") or key in seen or not val:
            raise _error(f"{expected} allows only one TZID= and one VALUE=",
                         line, position)
        seen[key] = (val, position)
        position += len(param) + 1
    at = len(head) + 1
    kind, where = seen.get("VALUE", ("DATE-TIME", at))
    kind = kind.upper()
    if kind not in ("DATE", "DATE-TIME"):
        raise _error("VALUE must be DATE or DATE-TIME", line, where)
    items = [body] if expected == "DTSTART" else body.split(",")
    out = []
    for item in items:
        out.append(_moment(line, expected, item, at, kind, seen.get("TZID")))
        at += len(item) + 1
    return out


def _moment(line, name, value, at, kind, tzid):
    utc = value[-1:] in ("Z", "z")
    body = value[:-1] if utc else value
    shape_ok = (len(body) == 8 if kind == "DATE" else
                len(body) == 15 and body[8] in "Tt")
    digits = body[:8] + body[9:]
    if not shape_ok or any(c not in _DIGITS for c in digits) or (utc and kind == "DATE"):
        raise _error(f"{name} value is malformed", line, at,
                     "use YYYYMMDD with VALUE=DATE, else YYYYMMDDTHHMMSS[Z]")
    if tzid and (utc or kind == "DATE"):
        raise _error("TZID cannot be combined with Z or VALUE=DATE", line, tzid[1])
    try:
        day = dt.date(int(body[:4]), int(body[4:6]), int(body[6:8]))
        if kind == "DATE":
            return day
        moment = dt.datetime.combine(
            day, dt.time(int(body[9:11]), int(body[11:13]), int(body[13:15])))
    except ValueError:
        raise _error(f"{name} is not a real date or time", line, at) from None
    if utc:
        return moment.replace(tzinfo=get_zone("UTC"))
    if tzid:
        return moment.replace(tzinfo=get_zone(tzid[0]))
    return moment
