"""Text to validated Rule."""
import datetime as dt

from .errors import ParseError
from .model import Freq, Rule, WeekdayNum, WEEKDAY_CODES
from .tokenizer import split_parts

_DIGITS = "0123456789"
_KNOWN = {"FREQ", "UNTIL", "COUNT", "INTERVAL", "BYSECOND", "BYMINUTE",
          "BYHOUR", "BYDAY", "BYMONTHDAY", "BYYEARDAY", "BYWEEKNO",
          "BYMONTH", "BYSETPOS", "WKST"}
MAX_NUMBER_DIGITS = 9


def _unsigned(token, name, pos, max_digits=MAX_NUMBER_DIGITS):
    if token == "" or len(token) > max_digits or any(c not in _DIGITS for c in token):
        raise ParseError(f"{name}: {token!r} is not a valid number", pos,
                         f"use 1 to {max_digits} ASCII digits")
    return int(token)


def _int_list(value, name, pos, lo, hi, signed, allow_zero=False):
    out = []
    for token in value.split(","):
        sign = 1
        body = token
        if signed and body[:1] in "+-" and body:
            sign = -1 if body[0] == "-" else 1
            body = body[1:]
        n = _unsigned(body, name, pos, 4) * sign
        magnitude = abs(n)
        zero_ok = allow_zero and n == 0
        if not zero_ok and (magnitude < lo or magnitude > hi or (n == 0)):
            rng = f"{lo}..{hi}" + (f" or -{hi}..-{lo}" if signed else "")
            raise ParseError(f"{name}={token} is out of range", pos,
                             f"allowed values: {rng}")
        if not signed and n < 0:
            raise ParseError(f"{name}={token} may not be negative", pos)
        if n not in out:
            out.append(n)
    return tuple(out)


def _weekday(token, name, pos):
    t = token.upper()
    if t not in WEEKDAY_CODES:
        raise ParseError(f"{name}: {token!r} is not a weekday", pos,
                         "use MO TU WE TH FR SA SU")
    return WEEKDAY_CODES.index(t)


def _byday(value, pos):
    out = []
    for token in value.split(","):
        code = token[-2:]
        prefix = token[:-2]
        wd = _weekday(code, "BYDAY", pos)
        ordinal = None
        if prefix:
            sign = 1
            body = prefix
            if body[0] in "+-":
                sign = -1 if body[0] == "-" else 1
                body = body[1:]
            n = _unsigned(body, "BYDAY", pos, 2)
            if n < 1 or n > 53:
                raise ParseError(f"BYDAY={token}: ordinal must be 1..53", pos,
                                 "0MO is invalid; use 1MO or -1MO")
            ordinal = n * sign
        item = WeekdayNum(wd, ordinal)
        if item not in out:
            out.append(item)
    return tuple(out)


def _until(value, pos):
    """Return (date or datetime, is_utc)."""
    v = value.upper()
    try:
        if len(v) == 8 and all(c in _DIGITS for c in v):
            return dt.date(int(v[:4]), int(v[4:6]), int(v[6:8])), False
        core, utc = (v[:-1], True) if v.endswith("Z") else (v, False)
        if len(core) == 15 and core[8] == "T" and all(
                c in _DIGITS for c in core[:8] + core[9:]):
            return dt.datetime(int(core[:4]), int(core[4:6]), int(core[6:8]),
                               int(core[9:11]), int(core[11:13]),
                               int(core[13:15])), utc
    except ValueError:
        raise ParseError(f"UNTIL={value} is not a real date or time", pos) from None
    raise ParseError(f"UNTIL={value} is malformed", pos,
                     "use YYYYMMDD, YYYYMMDDTHHMMSS or YYYYMMDDTHHMMSSZ")


def parse(text):
    """Parse rule text (optionally prefixed 'RRULE:') into a Rule.

    Raises ParseError for any syntax or range problem. Cross-part rules
    are checked separately by validate().
    """
    if isinstance(text, str) and text[:6].upper() == "RRULE:":
        text = text[6:]
    parts = split_parts(text)
    seen = {}
    for name, value, pos in parts:
        if name not in _KNOWN:
            hint = ("why and parse read Gregorian rules only; expand reads RSCALE"
                    if name in ("RSCALE", "SKIP") else None)
            raise ParseError(f"unknown rule part {name}", pos, hint)
        if name in seen:
            raise ParseError(f"{name} appears more than once", pos)
        seen[name] = (value, pos)
    if "FREQ" not in seen:
        raise ParseError("FREQ is required", 0, "add FREQ=DAILY, for example")
    kw = {}
    value, pos = seen["FREQ"]
    try:
        kw["freq"] = Freq[value.upper()]
    except KeyError:
        raise ParseError(f"FREQ={value} is not supported", pos,
                         "use SECONDLY, MINUTELY, HOURLY, DAILY, WEEKLY, "
                         "MONTHLY or YEARLY") from None
    if "COUNT" in seen:
        v, p = seen["COUNT"]
        kw["count"] = _unsigned(v, "COUNT", p)
        if kw["count"] < 1:
            raise ParseError("COUNT must be at least 1", p)
    if "INTERVAL" in seen:
        v, p = seen["INTERVAL"]
        kw["interval"] = _unsigned(v, "INTERVAL", p)
        if kw["interval"] < 1:
            raise ParseError("INTERVAL must be at least 1", p)
    if "UNTIL" in seen:
        v, p = seen["UNTIL"]
        kw["until"], kw["until_is_utc"] = _until(v, p)
    lists = (("BYSECOND", "by_second", 0, 60, False, True),
             ("BYMINUTE", "by_minute", 0, 59, False, True),
             ("BYHOUR", "by_hour", 0, 23, False, True),
             ("BYMONTHDAY", "by_monthday", 1, 31, True, False),
             ("BYYEARDAY", "by_yearday", 1, 366, True, False),
             ("BYWEEKNO", "by_weekno", 1, 53, True, False),
             ("BYMONTH", "by_month", 1, 12, False, False),
             ("BYSETPOS", "by_setpos", 1, 366, True, False))
    for name, attr, lo, hi, signed_or_zero, zero in lists:
        if name in seen:
            v, p = seen[name]
            if name in ("BYSECOND", "BYMINUTE", "BYHOUR"):
                kw[attr] = _int_list(v, name, p, lo, hi, False, allow_zero=True)
            else:
                kw[attr] = _int_list(v, name, p, lo, hi, signed_or_zero)
    if "BYDAY" in seen:
        kw["by_day"] = _byday(*seen["BYDAY"])
    if "WKST" in seen:
        v, p = seen["WKST"]
        kw["wkst"] = _weekday(v, "WKST", p)
    return Rule(**kw)
