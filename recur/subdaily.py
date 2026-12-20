"""HOURLY, MINUTELY and SECONDLY expansion.

Zoned series step in exact elapsed time (UTC), so a DST change can neither
repeat nor skip an interval; the wall-clock minute/second parts are then
re-applied inside each period. Floating series step on naive wall-clock."""
import datetime as dt

from .budget import Budget
from .engine import _Plan, _setpos
from .errors import ValidationError
from .model import Freq
from .zones import UTC, instant as _instant, resolve_local

_UNIT = {Freq.HOURLY: 3600, Freq.MINUTELY: 60, Freq.SECONDLY: 1}


def expand_subdaily(rule, dtstart, kind, budget):
    budget = budget or Budget()
    f = rule.freq
    step = dt.timedelta(seconds=_UNIT[f] * rule.interval)
    zone = dtstart.tzinfo if kind == "aware" else None
    naive_start = dtstart.replace(tzinfo=None)
    plan = _Plan(rule, naive_start)
    hours, minutes, seconds = (set(rule.by_hour), set(rule.by_minute),
                               sorted({min(s, 59) for s in rule.by_second}))
    until = rule.until
    if until is not None and kind == "aware":
        until = until.replace(tzinfo=UTC)
    try:
        base_utc = resolve_local(naive_start, zone).astimezone(UTC) if zone else None
    except OverflowError:
        raise ValidationError(
            "DTSTART is outside the range of UTC (years 1 to 9999), so a "
            "sub-daily series cannot be counted from it") from None
    emitted, last, k = 0, None, 0
    while True:
        try:
            # keep the zoned value: its `fold` tells the two 01:30s apart
            real = (base_utc + step * k).astimezone(zone) if zone else None
            local = real.replace(tzinfo=None) if zone else naive_start + step * k
        except (OverflowError, ValueError):
            return
        k += 1
        if until is not None and \
                local - until.replace(tzinfo=None) > dt.timedelta(days=2):
            return
        budget.spend(1)
        # BYxxx parts of the same or longer period LIMIT; shorter ones EXPAND
        if not plan.day_ok(local.date()):
            continue
        if hours and local.hour not in hours:
            continue
        if minutes and f is Freq.MINUTELY and local.minute not in minutes:
            continue
        if f is Freq.SECONDLY:
            if minutes and local.minute not in minutes:
                continue
            if seconds and min(local.second, 59) not in seconds:
                continue
            cands = [real if zone else local]
        else:
            mins = sorted(minutes) if (f is Freq.HOURLY and minutes) else [local.minute]
            secs = seconds or [local.second]
            src = real if zone else local
            cands = [src.replace(minute=m, second=s) for m in mins for s in secs]
        if rule.by_setpos:
            cands = _setpos(sorted(cands, key=_instant), rule.by_setpos)
        for c in cands:
            if c.replace(tzinfo=None) < naive_start:
                continue
            try:
                out = c.astimezone(UTC).astimezone(zone) if zone else c
            except (OverflowError, ValueError):
                return
            if last is not None and _instant(out) <= _instant(last):
                continue
            if until is not None and out > until:
                return
            last = out
            budget.found()
            yield out
            emitted += 1
            if rule.count is not None and emitted >= rule.count:
                return
