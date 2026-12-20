"""Expansion engine.

Every occurrence is computed from DTSTART's wall-clock time and the rule,
never from the previous occurrence, so DST changes cannot make times drift.
Candidates are built on naive wall-clock values and resolved to the zone at
the very end."""
import datetime as dt

from .budget import Budget
from .calendar_math import (MAX_YEAR, days_in_month, position_in_month,
                            position_in_year, week_info, year_day_numbers)
from .model import Freq, Rule
from .rscale import RscaleRule, expand_rscale, parse_rule
from .errors import ValidationError
from .validate import dtstart_kind, validate
from .zones import UTC, instant as _instant, resolve_local

_ONE_DAY = dt.timedelta(days=1)


class _Plan:
    """Rule plus the defaults taken from DTSTART."""

    def __init__(self, rule, start):
        self.rule = rule
        f = rule.freq
        self.months = set(rule.by_month)
        self.monthdays = set(rule.by_monthday)
        self.yeardays = set(rule.by_yearday)
        self.weeknos = set(rule.by_weekno)
        self.days = list(rule.by_day)
        self.default_weekday = None
        if f is Freq.YEARLY:
            spec = rule.by_weekno or rule.by_yearday or rule.by_monthday or rule.by_day
            if not spec:
                self.monthdays = {start.day}
                if not self.months:
                    self.months = {start.month}
            elif rule.by_weekno and not (rule.by_yearday or rule.by_monthday or rule.by_day):
                self.default_weekday = start.weekday()
        elif f is Freq.MONTHLY:
            if not (rule.by_monthday or rule.by_day):
                self.monthdays = {start.day}
        elif f is Freq.WEEKLY:
            if not rule.by_day:
                self.default_weekday = start.weekday()
        # ordinals count inside the month for MONTHLY, or YEARLY with BYMONTH
        self.ordinal_in_month = f is Freq.MONTHLY or (
            f is Freq.YEARLY and bool(rule.by_month))

    def failing_part(self, d):
        """Name of the first BYxxx part that rejects day `d`, else None."""
        if self.months and d.month not in self.months:
            return "BYMONTH"
        if self.weeknos:
            _, n, total = week_info(d, self.rule.wkst)
            if n not in self.weeknos and (n - total - 1) not in self.weeknos:
                return "BYWEEKNO"
        if self.yeardays:
            p, n = year_day_numbers(d)
            if p not in self.yeardays and n not in self.yeardays:
                return "BYYEARDAY"
        if self.monthdays:
            dim = days_in_month(d.year, d.month)
            if d.day not in self.monthdays and (d.day - dim - 1) not in self.monthdays:
                return "BYMONTHDAY"
        if self.days and not self._weekday_ok(d):
            return "BYDAY"
        if self.default_weekday is not None and d.weekday() != self.default_weekday:
            return "DTSTART-WEEKDAY"
        return None

    def day_ok(self, d):
        return self.failing_part(d) is None

    def _weekday_ok(self, d):
        wd = d.weekday()
        for item in self.days:
            if item.weekday != wd:
                continue
            if item.ordinal is None:
                return True
            pos, neg = (position_in_month(d) if self.ordinal_in_month
                        else position_in_year(d))
            if item.ordinal in (pos, neg):
                return True
        return False


def _period_days(rule, plan, start, k):
    """Candidate days (superset) of period number k, or None when the
    period lies beyond year 9999."""
    f = rule.freq
    n = rule.interval * k
    try:
        if f is Freq.DAILY:
            d = start.date() + dt.timedelta(days=n)
            return [d]
        if f is Freq.WEEKLY:
            # day numbers, so a week that sticks out of years 1..9999 is
            # trimmed to the days that exist instead of being dropped
            first = start.toordinal() - (start.weekday() - rule.wkst) % 7 + 7 * n
            if first > dt.date.max.toordinal():
                return None
            return [dt.date.fromordinal(i) for i in range(first, first + 7)
                    if 1 <= i <= dt.date.max.toordinal()]
        if f is Freq.MONTHLY:
            m0 = start.year * 12 + start.month - 1 + n
            year, month = divmod(m0, 12)
            month += 1
            if year > MAX_YEAR:
                return None
            if plan.months and month not in plan.months:
                return []
            return [dt.date(year, month, i + 1)
                    for i in range(days_in_month(year, month))]
        year = start.year + n  # YEARLY
        if year > MAX_YEAR:
            return None
        months = sorted(plan.months) if plan.months else range(1, 13)
        return [dt.date(year, m, i + 1) for m in months
                for i in range(days_in_month(year, m))]
    except (OverflowError, ValueError):
        return None


def _times(rule, start):
    hours = rule.by_hour or (start.hour,)
    minutes = rule.by_minute or (start.minute,)
    seconds = sorted({min(s, 59) for s in rule.by_second}) or [start.second]
    return [dt.time(h, m, s) for h in sorted(hours)
            for m in sorted(minutes) for s in seconds]


def _setpos(cands, positions):
    """Pick 1-based (negative: from the end) positions of a sorted list."""
    out = set()
    size = len(cands)
    for p in positions:
        i = p - 1 if p > 0 else size + p
        if 0 <= i < size:
            out.add(i)
    return [cands[i] for i in sorted(out)]


def expand(rule, dtstart, tz=None, budget=None):
    """Lazily yield the occurrences of `rule` starting at `dtstart`.

    dtstart: date, naive datetime (floating), or aware datetime.
    tz: tzinfo to attach to a naive dtstart (optional).
    Yields dates for a date dtstart, otherwise datetimes (aware when a zone
    is known). Raises RecurError subclasses only.
    """
    if isinstance(rule, str):
        rule = parse_rule(rule)
    if not isinstance(rule, (Rule, RscaleRule)):
        raise ValidationError("rule must be rule text or a parsed Rule")
    if tz is not None and isinstance(dtstart, dt.datetime) and dtstart.tzinfo is None:
        dtstart = dtstart.replace(tzinfo=tz)
    kind = dtstart_kind(dtstart)
    if isinstance(rule, RscaleRule):
        yield from expand_rscale(rule, dtstart, kind, budget)
        return
    validate(rule, kind)
    if rule.freq in (Freq.HOURLY, Freq.MINUTELY, Freq.SECONDLY):
        from .subdaily import expand_subdaily
        yield from expand_subdaily(rule, dtstart, kind, budget)
        return
    budget = budget or Budget()
    zone = dtstart.tzinfo if kind == "aware" else None
    naive_start = dtstart.replace(tzinfo=None) if kind != "date" else \
        dt.datetime.combine(dtstart, dt.time())
    plan = _Plan(rule, naive_start)
    times = _times(rule, naive_start) if kind != "date" else [dt.time()]
    until = None
    if rule.until is not None:
        until = rule.until
        if kind == "aware":
            until = until.replace(tzinfo=UTC)
    emitted = 0
    last = None
    k = 0
    while True:
        days = _period_days(rule, plan, naive_start, k)
        if days is None:
            return
        k += 1
        if until is not None and days:
            bound = until.date() if isinstance(until, dt.datetime) else until
            if days[0] - bound > _ONE_DAY:   # subtracting cannot overflow
                return
        budget.spend(max(len(days), 1))
        # BYSETPOS picks positions from the WHOLE period ("the first weekday
        # of the month" is a property of the month). DTSTART only cuts off
        # earlier results afterwards.
        cands = [dt.datetime.combine(d, t) for d in days if plan.day_ok(d)
                 for t in times]
        if rule.by_setpos:
            cands = _setpos(cands, rule.by_setpos)
        for c in cands:
            if c < naive_start:
                continue
            try:
                out = resolve_local(c, zone) if zone is not None else c
            except (OverflowError, ValueError):
                return
            # A skipped local day (e.g. Samoa 2011) can make two wall-clock
            # times resolve to the same instant; instances count once.
            if last is not None and _instant(out) <= _instant(last):
                continue
            if until is not None:
                cmp = out if kind != "date" else out.date()
                if cmp > until:
                    return
            last = out
            budget.found()
            yield out.date() if kind == "date" else out
            emitted += 1
            if rule.count is not None and emitted >= rule.count:
                return
