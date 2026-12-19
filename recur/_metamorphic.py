"""Metamorphic checks: laws any correct engine must obey.

The other checks compare the engine with an expected answer (RFC tables, a
brute-force reference, dateutil). These need no expected answer at all. They
take a random rule, change it in a way whose effect is known for certain, and
check that the output changed exactly that way. A bug that the reference
shares with the engine (a common misreading of the RFC) can still be caught
here, because the laws do not depend on how a rule is read.

Laws (D = date-based rules, floating start):
  prefix     COUNT=k gives the first k results of the same rule without COUNT
  until      UNTIL = the k-th result gives exactly the first k results
  shift400   moving DTSTART (and UNTIL) 400 years later gives the same series
             moved 400 years (the Gregorian calendar repeats every 146097 days,
             a whole number of weeks)
  utc        a UTC start gives the same wall times as a floating start
  roundtrip  parse(rule.to_text()) is the same rule and the same series
  why        explain.why() agrees with the engine on every day in the range
"""
import dataclasses
import datetime as dt
import itertools
import random

from . import Budget, RecurError, expand, parse
from ._fuzz import random_rule, random_start, random_subdaily_rule

UTC = dt.timezone.utc


def _shift_years(value, years):
    return value.replace(year=value.year + years)


def _series(rule, start, limit=None):
    it = expand(rule, start, budget=Budget(60000))
    return list(it if limit is None else itertools.islice(it, limit))


def check_one(text, start):
    """Return a list of (law, detail) failures for one rule and start."""
    rule = parse(text)
    try:
        base = _series(rule, start)
    except RecurError:
        return None          # rejected or over budget: nothing to compare
    fails = []

    def fail(law, detail):
        fails.append((law, detail))

    if rule.count is not None and base:
        try:
            open_ended = _series(dataclasses.replace(rule, count=None), start,
                                 len(base))
            if open_ended != base:
                fail("prefix", f"{open_ended[:3]} vs {base[:3]}")
        except RecurError as e:
            fail("prefix", f"unbounded form raised {type(e).__name__}")

    if base:
        k = max(1, len(base) // 2)
        cut = dataclasses.replace(rule, count=None, until=base[k - 1],
                                  until_is_utc=False)
        try:
            got = _series(cut, start)
            if got != base[:k]:
                fail("until", f"k={k} {got[:3]} vs {base[:k][:3]}")
        except RecurError as e:
            fail("until", f"raised {type(e).__name__}: {e}")

        far = _shift_years(start, 400)
        moved = dataclasses.replace(
            rule, until=None if rule.until is None else _shift_years(rule.until, 400))
        try:
            got = _series(moved, far)
            want = [_shift_years(b, 400) for b in base]
            if got != want:
                fail("shift400", f"{got[:3]} vs {want[:3]}")
        except RecurError as e:
            fail("shift400", f"raised {type(e).__name__}: {e}")

        aware = [b.replace(tzinfo=UTC) for b in base]
        r_utc = dataclasses.replace(
            rule, until=None if rule.until is None else rule.until,
            until_is_utc=rule.until is not None)
        try:
            got = _series(r_utc, start.replace(tzinfo=UTC))
            if got != aware:
                fail("utc", f"{got[:3]} vs {aware[:3]}")
        except RecurError as e:
            fail("utc", f"raised {type(e).__name__}: {e}")

    again = parse(rule.to_text())
    if again != rule:
        fail("roundtrip", f"{rule.to_text()!r} parsed differently")

    return fails


def check_why(text, start, max_days=400):
    """why() must agree with expand() on every day of the first stretch."""
    from .explain import why
    rule = parse(text)
    try:
        base = _series(rule, start)
    except RecurError:
        return None
    if not base or rule.freq.name in ("HOURLY", "MINUTELY", "SECONDLY"):
        return []
    days_in = {b.date() for b in base}
    first = start.date()
    last = min(max(days_in), first + dt.timedelta(days=max_days))
    fails = []
    day = first
    while day <= last:
        try:
            v = why(rule, start, day)
        except RecurError:
            return []
        if v.occurs != (day in days_in):
            fails.append(("why", f"{text!r} {day}: why={v.occurs} "
                                 f"engine={day in days_in}"))
            break
        day += dt.timedelta(days=1)
    return fails


def run(seed, cases, with_why=True):
    """Return (checked, skipped, failures)."""
    rng = random.Random(seed)
    checked = skipped = 0
    failures = []
    for i in range(cases):
        text = random_subdaily_rule(rng) if i % 4 == 3 else random_rule(rng)
        start = random_start(rng)
        res = check_one(text, start)
        if res is None:
            skipped += 1
            continue
        checked += 1
        if with_why:
            res = res + (check_why(text, start) or [])
        for law, detail in res:
            failures.append((law, text, start, detail))
    return checked, skipped, failures
