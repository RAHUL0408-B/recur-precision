"""RFC 7529: repeat rules counted in another calendar (RSCALE).

Supported: GREGORIAN, HEBREW, ETHIOPIC, COPTIC and ISLAMIC-CIVIL, which are
all plain arithmetic, with FREQ=YEARLY or MONTHLY, INTERVAL, COUNT, UNTIL,
BYMONTH (including the leap month 5L), BYMONTHDAY and SKIP. Calendars that
need astronomy (CHINESE and others) and other rule parts are refused."""
import dataclasses
import datetime as dt

from .budget import Budget
from .errors import ParseError, ValidationError
from .model import Freq, Rule
from .parser import parse
from .tokenizer import split_parts
from .validate import validate
from .zones import UTC, instant, resolve_local

_LAST = dt.date.max.toordinal()
_KEPT = ("FREQ", "INTERVAL", "COUNT", "UNTIL", "BYMONTHDAY")


# Each calendar answers: in year y, which months are there, and where does
# each start? As [(month code, first day as a Python ordinal, length)].

def _months(first, lengths, codes=None):
    out = []
    for i, length in enumerate(lengths):
        out.append((codes[i] if codes else str(i + 1), first, length))
        first += length
    return out


class _Gregorian:
    name = "Gregorian"
    last_year = 9999

    def year_of(self, ordinal):
        return dt.date.fromordinal(ordinal).year

    def longest(self, code):
        return (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[int(code) - 1]

    def months(self, year):
        feb = 29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28
        return _months(dt.date(year, 1, 1).toordinal(),
                       (31, feb, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31))


class _Counted:
    """A calendar that counts days from year 1; subclasses give new_year()."""

    def year_of(self, ordinal):
        year = max(1, (ordinal - self.new_year(1)) // 366)
        while self.new_year(year + 1) <= ordinal:
            year += 1
        return year if self.new_year(year) <= ordinal else 0


class _Coptic(_Counted):
    """Twelve months of 30 days, then 5 days (6 in a leap year)."""
    last_year = 10000

    def __init__(self, name, epoch):
        self.name, self.epoch = name, epoch

    def new_year(self, year):
        return self.epoch + 365 * (year - 1) + year // 4

    def longest(self, code):
        return 6 if code == "13" else 30

    def months(self, year):
        extra = 6 if year % 4 == 3 else 5
        return _months(self.new_year(year), (30,) * 12 + (extra,))


class _IslamicCivil(_Counted):
    """The tabular (civil) calendar: 30 and 29 days alternate."""
    name = "Islamic civil"
    last_year = 9700

    def new_year(self, year):
        return dt.date(622, 7, 19).toordinal() + 354 * (year - 1) + (3 + 11 * year) // 30

    def longest(self, code):
        return 30 if code == "12" or int(code) % 2 else 29

    def months(self, year):
        leap = (14 + 11 * year) % 30 < 11
        return _months(self.new_year(year), (30, 29) * 5 + (30, 30 if leap else 29))


class _Hebrew(_Counted):
    name = "Hebrew"
    last_year = 13770
    _EPOCH = -1373427                       # 1 Tishri of year 1

    def _elapsed(self, year):
        months = (235 * year - 234) // 19
        day = months * 29 + (12084 + 13753 * months) // 25920
        return day + 1 if (3 * (day + 1)) % 7 < 3 else day

    def new_year(self, year):
        before, this, after = (self._elapsed(y) for y in (year - 1, year, year + 1))
        late = 2 if after - this == 356 else 1 if this - before == 382 else 0
        return self._EPOCH + this + late

    def longest(self, code):
        return 29 if code in ("4", "6", "8", "10", "12") else 30

    def months(self, year):
        first = self.new_year(year)
        size = self.new_year(year + 1) - first
        heshvan = 30 if size % 10 == 5 else 29
        kislev = 29 if size % 10 == 3 else 30
        lengths = [30, heshvan, kislev, 29, 30]
        codes = ["1", "2", "3", "4", "5"]
        if (7 * year + 1) % 19 < 7:         # leap year: Adar I
            lengths.append(30)
            codes.append("5L")
        lengths += [29, 30, 29, 30, 29, 30, 29]
        codes += [str(n) for n in range(6, 13)]
        return _months(first, lengths, codes)


CALENDARS = {
    "GREGORIAN": _Gregorian(),
    "HEBREW": _Hebrew(),
    "ETHIOPIC": _Coptic("Ethiopic", dt.date(8, 8, 27).toordinal()),
    "COPTIC": _Coptic("Coptic", dt.date(284, 8, 29).toordinal()),
    "ISLAMIC-CIVIL": _IslamicCivil(),
}


@dataclasses.dataclass(frozen=True)
class RscaleRule:
    calendar: str
    base: Rule             # FREQ, INTERVAL, COUNT, UNTIL, BYMONTHDAY
    months: tuple = ()     # month codes such as "5" or "5L"
    skip: str = "OMIT"


def parse_rule(text):
    """Any rule text: a Rule, or an RscaleRule if it has RSCALE."""
    if not isinstance(text, str) or "RSCALE" not in text[:5000].upper():
        return parse(text)
    body = text[6:] if text[:6].upper() == "RRULE:" else text
    seen = {}
    for name, value, pos in split_parts(body):
        if name in seen:
            raise ParseError(f"{name} appears more than once", pos)
        if name not in _KEPT + ("RSCALE", "BYMONTH", "SKIP"):
            raise ParseError(f"{name} is not supported together with RSCALE", pos,
                             "use FREQ, INTERVAL, COUNT, UNTIL, BYMONTH, "
                             "BYMONTHDAY and SKIP")
        seen[name] = (value, pos)
    if "RSCALE" not in seen:
        return parse(text)
    calendar = seen["RSCALE"][0].upper()
    if calendar not in CALENDARS:
        raise ParseError(f"calendar {ascii(calendar)[:30]} is not supported",
                         seen["RSCALE"][1], "use " + ", ".join(CALENDARS))
    skip = seen.get("SKIP", ("OMIT", 0))[0].upper()
    if skip not in ("OMIT", "BACKWARD", "FORWARD"):
        raise ParseError("SKIP must be OMIT, BACKWARD or FORWARD", seen["SKIP"][1])
    try:
        base = parse(";".join(f"{n}={seen[n][0]}" for n in _KEPT if n in seen))
    except ParseError as error:
        raise ParseError(error.message, None, error.hint) from None
    if base.freq not in (Freq.YEARLY, Freq.MONTHLY):
        raise ValidationError("RSCALE needs FREQ=YEARLY or FREQ=MONTHLY")
    months = ()
    if "BYMONTH" in seen:
        value, pos = seen["BYMONTH"]
        count = 13 if calendar in ("ETHIOPIC", "COPTIC") else 12
        known = [str(n) for n in range(1, count + 1)]
        if calendar == "HEBREW":
            known.append("5L")
        months = tuple(dict.fromkeys(v.upper().lstrip("0") for v in value.split(",")))
        if any(m not in known for m in months):
            raise ParseError(f"BYMONTH has a month the {calendar} calendar "
                             "does not have", pos)
    if months and base.by_monthday and skip == "OMIT":
        longest = max(CALENDARS[calendar].longest(m) for m in months)
        if all(abs(d) > longest for d in base.by_monthday):
            raise ValidationError("this rule can never match: no chosen month "
                                  f"of the {calendar} calendar is that long")
    return RscaleRule(calendar, base, months, skip)


def _days(month, wanted, skip):
    """The ordinals of the wanted days of one month."""
    _, first, length = month
    for day in wanted:
        real = day if day > 0 else length + 1 + day
        if 1 <= real <= length:
            yield first + real - 1
        elif skip == "BACKWARD":
            yield first + length - 1 if real > length else first - 1
        elif skip == "FORWARD":
            yield first + length if real > length else first


def _periods(rule, calendar, year, code):
    """Yield the months to look at, one list per FREQ period."""
    step = rule.base.interval
    if rule.base.freq is Freq.YEARLY:
        while year <= calendar.last_year:
            months = calendar.months(year)
            have = {m[0]: m for m in months}
            if rule.months:
                chosen = []
                for wanted in rule.months:
                    if wanted not in have:          # only a leap month can be
                        if rule.skip == "OMIT":
                            continue
                        wanted = "5" if rule.skip == "BACKWARD" else "6"
                    chosen.append(have[wanted])
            elif rule.base.by_monthday:
                chosen = months
            else:
                if code not in have and rule.skip != "OMIT":
                    code_now = "5" if rule.skip == "BACKWARD" else "6"
                else:
                    code_now = code
                chosen = [have[code_now]] if code_now in have else []
            yield chosen
            year += step
        return
    months = calendar.months(year)
    index = [m[0] for m in months].index(code)
    while True:
        month = months[index]
        yield [month] if not rule.months or month[0] in rule.months else []
        index += step
        while index >= len(months):
            index -= len(months)
            year += 1
            if year > calendar.last_year:
                return
            months = calendar.months(year)


def expand_rscale(rule, dtstart, kind, budget=None):
    """Occurrences of an RscaleRule; same contract as engine.expand."""
    validate(rule.base, kind)
    calendar = CALENDARS[rule.calendar]
    budget = budget or Budget()
    start = dtstart.date() if kind != "date" else dtstart
    zone = dtstart.tzinfo if kind == "aware" else None
    year = calendar.year_of(start.toordinal())
    if year < 1:
        raise ValidationError(f"the start is before year 1 of the {calendar.name} "
                              "calendar")
    code, first, _ = next(m for m in reversed(calendar.months(year))
                          if m[1] <= start.toordinal())
    days = rule.base.by_monthday or (start.toordinal() - first + 1,)
    until = rule.base.until
    if until is not None and kind == "aware":
        until = instant(until.replace(tzinfo=UTC))
    last, emitted = start.toordinal() - 1, 0
    for months in _periods(rule, calendar, year, code):
        found = sorted({n for m in months for n in _days(m, days, rule.skip)})
        budget.spend(31)
        for ordinal in found:
            if ordinal <= last:
                continue
            if ordinal > _LAST:
                return
            last = ordinal
            value = dt.date.fromordinal(ordinal)
            if kind != "date":
                value = dt.datetime.combine(value, dtstart.time())
                if zone is not None:
                    value = resolve_local(value.replace(tzinfo=None), zone)
            if until is not None and instant(value) > until:
                return
            budget.found()
            yield value
            emitted += 1
            if emitted == rule.base.count:
                return
