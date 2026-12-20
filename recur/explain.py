"""Plain-English descriptions and per-date reasons.

`explain(rule)` says what a rule means. `why(rule, start, day)` says why a
given day is, or is not, in the series, naming the exact rule part that
decided it."""
import datetime as dt
from dataclasses import dataclass
from typing import List

from .budget import Budget
from .calendar_math import days_in_month, position_in_month, position_in_year, week_info
from .engine import _Plan, expand
from .errors import BudgetExceededError
from .model import Freq
from .parser import parse
from .rscale import CALENDARS, RscaleRule, parse_rule
from .validate import dtstart_kind, validate

_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_MONTHS = ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"]
_UNIT = {Freq.SECONDLY: "second", Freq.MINUTELY: "minute", Freq.HOURLY: "hour",
         Freq.DAILY: "day", Freq.WEEKLY: "week", Freq.MONTHLY: "month",
         Freq.YEARLY: "year"}


def _ord(n):
    if n == -1:
        return "last"
    sign = "" if n > 0 else " to last"
    n = abs(n)
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}{sign}"


def _join(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def _time_phrase(rule):
    """'at 09:00 and 17:00', 'at minute 0 and 30', ... or None."""
    if rule.by_hour and not rule.by_minute:
        # the minute comes from DTSTART, which is not known here
        phrase = "in hour " + _join(str(h) for h in rule.by_hour)
        if rule.by_second:
            phrase += " at second " + _join(str(x) for x in rule.by_second)
        return phrase
    if rule.by_hour:
        stamps = [f"{h:02d}:{m:02d}" + (f":{x:02d}" if rule.by_second else "")
                  for h in rule.by_hour for m in rule.by_minute
                  for x in (rule.by_second or (0,))]
        return "at " + _join(stamps)
    if rule.by_minute:
        return "at minute " + _join(str(m) for m in rule.by_minute)
    if rule.by_second:
        return "at second " + _join(str(x) for x in rule.by_second)
    return None


def _explain_rscale(rule):
    base = rule.base
    unit = _UNIT[base.freq]
    head = f"Every {unit}" if base.interval == 1 else f"Every {base.interval} {unit}s"
    bits = [f"{head} of the {CALENDARS[rule.calendar].name} calendar"]
    if rule.months:
        bits.append("in month " + _join(rule.months))
    if base.by_monthday:
        bits.append("on day " + _join(str(d) for d in base.by_monthday)
                    + " of the month")
    if rule.skip != "OMIT":
        way = "earlier" if rule.skip == "BACKWARD" else "later"
        bits.append(f"moving a missing date {way}")
    if base.count:
        bits.append(f"for {base.count} occurrences")
    if base.until:
        bits.append(f"until {base.until}")
    return " ".join(bits) + "."


def explain(rule):
    """One sentence describing `rule`."""
    if isinstance(rule, str):
        rule = parse_rule(rule)
    if isinstance(rule, RscaleRule):
        return _explain_rscale(rule)
    unit = _UNIT[rule.freq]
    head = f"Every {unit}" if rule.interval == 1 else f"Every {rule.interval} {unit}s"
    bits = [head]
    if rule.by_month:
        bits.append("in " + _join(_MONTHS[m - 1] for m in rule.by_month))
    if rule.by_weekno:
        bits.append("in week " + _join(str(w) for w in rule.by_weekno)
                    + f" of the year (weeks start on {_DAYS[rule.wkst]})")
    if rule.by_yearday:
        bits.append("on day " + _join(_ord(d) if d < 0 else str(d) for d in rule.by_yearday)
                    + " of the year")
    if rule.by_monthday:
        bits.append("on the " + _join(_ord(d) for d in rule.by_monthday)
                    + " day of the month")
    if rule.by_day:
        parts = [("the " + _ord(d.ordinal) + " " if d.ordinal else "") + _DAYS[d.weekday]
                 for d in rule.by_day]
        bits.append("on " + _join(parts))
    phrase = _time_phrase(rule)
    if phrase:
        bits.append(phrase)
    if rule.by_setpos:
        bits.append("keeping only the " + _join(_ord(p) for p in rule.by_setpos)
                    + f" match in each {unit}")
    if rule.count is not None:
        bits.append(f"for {rule.count} occurrence" + ("" if rule.count == 1 else "s"))
    if rule.until is not None:
        stamp = "%d %B %Y"
        if isinstance(rule.until, dt.datetime):
            stamp += " %H:%M UTC" if rule.until_is_utc else " %H:%M"
        bits.append("until " + rule.until.strftime(stamp))
    return " ".join(bits) + "."


@dataclass
class Verdict:
    occurs: bool
    lines: List[str]

    def __str__(self):
        return ("YES" if self.occurs else "NO") + "\n" + "\n".join("  " + x for x in self.lines)


def _period_index(rule, start, day):
    f = rule.freq
    if f is Freq.YEARLY:
        return day.year - start.year
    if f is Freq.MONTHLY:
        return (day.year * 12 + day.month) - (start.year * 12 + start.month)
    if f is Freq.WEEKLY:
        s0 = start.toordinal() - (start.weekday() - rule.wkst) % 7
        return (day.toordinal() - s0) // 7
    return (day - start).days


def _detail(plan, part, d):
    rule = plan.rule
    if part == "BYMONTH":
        return f"{_MONTHS[d.month - 1]} is not in BYMONTH={','.join(map(str, rule.by_month))}"
    if part == "BYWEEKNO":
        _, n, total = week_info(d, rule.wkst)
        return f"{d} is in week {n} of {total}, not in BYWEEKNO={','.join(map(str, rule.by_weekno))}"
    if part == "BYYEARDAY":
        return f"{d} is day {d.timetuple().tm_yday} of the year, not in BYYEARDAY"
    if part == "BYMONTHDAY":
        dim = days_in_month(d.year, d.month)
        return (f"day {d.day} (or {d.day - dim - 1} from the end) is not in "
                f"BYMONTHDAY={','.join(map(str, sorted(plan.monthdays)))}")
    if part == "BYDAY":
        pos, neg = (position_in_month(d) if plan.ordinal_in_month else position_in_year(d))
        return (f"this is the {_ord(pos)} {_DAYS[d.weekday()]} of the "
                f"{'month' if plan.ordinal_in_month else 'year'} (the {_ord(neg)} one), "
                "which BYDAY does not allow")
    if part == "DTSTART-WEEKDAY":
        return (f"no weekday was given, so the weekday of DTSTART "
                f"({_DAYS[plan.default_weekday]}) is used, but {d} is a {_DAYS[d.weekday()]}")
    return part


def why(rule, dtstart, day, budget_days=200_000):
    """Explain why `day` is or is not an occurrence of `rule`.

    Raises ValidationError for a rule that expand() would refuse, and
    BudgetExceededError if more than `budget_days` occurrences lie before
    `day`: an unfinished search must not be reported as "NO"."""
    if isinstance(rule, str):
        rule = parse(rule)
    if isinstance(day, dt.datetime):
        day = day.date()
    kind = dtstart_kind(dtstart)
    validate(rule, kind)
    start = dtstart.date() if isinstance(dtstart, dt.datetime) else dtstart
    naive = (dtstart.replace(tzinfo=None) if kind != "date"
             else dt.datetime.combine(dtstart, dt.time()))
    lines = []
    if day < start:
        return Verdict(False, [f"{day} is before DTSTART ({start})"])
    plan = _Plan(rule, naive)
    if rule.freq in (Freq.DAILY, Freq.WEEKLY, Freq.MONTHLY, Freq.YEARLY):
        idx = _period_index(rule, start, day)
        if idx % rule.interval:
            lines.append(f"its {_UNIT[rule.freq]} is number {idx} after DTSTART, and "
                         f"INTERVAL={rule.interval} only uses every {rule.interval}th")
            return Verdict(False, lines)
        lines.append(f"INTERVAL={rule.interval}: this {_UNIT[rule.freq]} is selected")
    bad = plan.failing_part(day)
    if bad:
        return Verdict(False, [_detail(plan, bad, day)])
    lines.append(f"{_DAYS[day.weekday()]} {day} passes every date filter of the rule")
    for seen, got in enumerate(expand(rule, dtstart, budget=Budget(budget_days))):
        g = got.date() if isinstance(got, dt.datetime) else got
        if g == day:
            lines.append("it is produced by the rule")
            return Verdict(True, lines)
        if g > day:
            break
        if seen >= budget_days:
            raise BudgetExceededError(
                f"{day} is more than {budget_days} occurrences after DTSTART; "
                "too far to decide")
    if rule.by_setpos:
        lines.append("BYSETPOS keeps only some matches of its period, and this day "
                     "is not one of them")
    elif rule.count is not None:
        lines.append(f"COUNT={rule.count} occurrences were already used up")
    elif rule.until is not None:
        lines.append("it is after UNTIL")
    else:
        lines.append("DTSTART's time of day does not match, or it is before DTSTART")
    return Verdict(False, lines)
