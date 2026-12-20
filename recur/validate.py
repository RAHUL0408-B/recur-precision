"""Cross-part rules from RFC 5545 section 3.3.10."""
import datetime as dt

from .errors import ValidationError
from .model import Freq


def dtstart_kind(dtstart):
    """'date', 'floating' or 'aware'."""
    if isinstance(dtstart, dt.datetime):
        return "floating" if dtstart.tzinfo is None else "aware"
    if isinstance(dtstart, dt.date):
        return "date"
    raise ValidationError("dtstart must be a date or datetime")


_MAX_DIM = {1: 31, 2: 29, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31,
            9: 30, 10: 31, 11: 30, 12: 31}


def _monthday_can_match(rule):
    months = rule.by_month or tuple(_MAX_DIM)
    return any(abs(d) <= _MAX_DIM[m] for d in rule.by_monthday for m in months)


def _setpos_unreachable(rule, kind):
    """True if no BYSETPOS value can ever select anything.

    A DAILY period holds one day and a WEEKLY period seven, so the set
    in each period has at most days x times members. A position beyond
    that size can never be picked (for example BYSETPOS=2 with
    FREQ=DAILY and no BYHOUR).
    """
    if rule.freq is Freq.DAILY:
        days = 1
    elif rule.freq is Freq.WEEKLY:
        days = 7
    else:
        return False
    if kind == "date":
        times = 1
    else:
        times = (len(set(rule.by_hour)) or 1) * (len(set(rule.by_minute)) or 1) \
            * (len(set(rule.by_second)) or 1)
    return all(abs(p) > days * times for p in rule.by_setpos)


def validate(rule, kind):
    f = rule.freq
    if rule.by_setpos and _setpos_unreachable(rule, kind):
        raise ValidationError(
            "this rule can never match: BYSETPOS "
            f"{', '.join(str(p) for p in rule.by_setpos)} is larger than "
            "the number of occurrences in one period")
    if rule.by_monthday and not _monthday_can_match(rule):
        raise ValidationError(
            "this rule can never match: no month in BYMONTH has a day "
            f"{', '.join(str(d) for d in rule.by_monthday)} "
            "(for example 30 February)")
    if rule.count is not None and rule.until is not None:
        raise ValidationError("COUNT and UNTIL may not both appear (RFC 5545)")
    if any(d.ordinal is not None for d in rule.by_day):
        if f not in (Freq.MONTHLY, Freq.YEARLY):
            raise ValidationError(
                "BYDAY with a number (like 1MO) is only allowed with "
                "FREQ=MONTHLY or FREQ=YEARLY")
        if f is Freq.YEARLY and rule.by_weekno:
            raise ValidationError(
                "BYDAY with a number is not allowed with BYWEEKNO")
        # counted inside a month, and no month has a sixth Monday
        if (f is Freq.MONTHLY or rule.by_month) and all(
                d.ordinal is not None and abs(d.ordinal) > 5 for d in rule.by_day):
            raise ValidationError(
                "this rule can never match: a month has at most five of any "
                "weekday, so the BYDAY number must be between -5 and 5")
    if rule.by_weekno and f is not Freq.YEARLY:
        raise ValidationError("BYWEEKNO is only allowed with FREQ=YEARLY")
    if rule.by_yearday and f in (Freq.DAILY, Freq.WEEKLY, Freq.MONTHLY):
        raise ValidationError(
            "BYYEARDAY is not allowed with FREQ=DAILY, WEEKLY or MONTHLY")
    if rule.by_monthday and f is Freq.WEEKLY:
        raise ValidationError("BYMONTHDAY is not allowed with FREQ=WEEKLY")
    if rule.by_setpos and not (
            rule.by_month or rule.by_weekno or rule.by_yearday or
            rule.by_monthday or rule.by_day or rule.by_hour or
            rule.by_minute or rule.by_second):
        raise ValidationError("BYSETPOS needs at least one other BYxxx part")
    if kind == "date" and (rule.by_hour or rule.by_minute or rule.by_second):
        raise ValidationError(
            "BYHOUR, BYMINUTE and BYSECOND need a DTSTART with a time")
    if f in (Freq.HOURLY, Freq.MINUTELY, Freq.SECONDLY) and kind == "date":
        raise ValidationError("sub-daily FREQ needs a DTSTART with a time")
    if rule.until is not None:
        u = rule.until
        if kind == "date":
            if isinstance(u, dt.datetime):
                raise ValidationError(
                    "DTSTART is a date, so UNTIL must be a date too")
        elif not isinstance(u, dt.datetime):
            raise ValidationError(
                "DTSTART has a time, so UNTIL must have a time too")
        elif kind == "aware" and not rule.until_is_utc:
            raise ValidationError(
                "DTSTART has a time zone, so UNTIL must be UTC (end with Z)")
        elif kind == "floating" and rule.until_is_utc:
            raise ValidationError(
                "DTSTART is floating, so UNTIL must not end with Z")
