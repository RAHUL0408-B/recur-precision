"""Edges of the calendar, and questions that must not run for minutes."""
import datetime as dt
import time
from itertools import islice
from zoneinfo import ZoneInfo

import pytest

import recur

NY = ZoneInfo("America/New_York")
IST = ZoneInfo("Asia/Kolkata")
START = dt.datetime(2026, 1, 1, 9, 30)


def first(rule, start, n=3):
    return list(islice(recur.expand(rule, start), n))


@pytest.mark.parametrize("rule, start", [
    ("FREQ=DAILY;UNTIL=99991231T235959", START),
    ("FREQ=DAILY;UNTIL=99991231", START.date()),
    ("FREQ=HOURLY;UNTIL=99991231T235959", START),
    ("FREQ=HOURLY;UNTIL=99991231T235959Z", START.replace(tzinfo=NY)),
])
def test_until_on_the_last_day_python_has(rule, start):
    assert len(first(rule, start)) == 3


def test_year_1_east_of_utc_is_not_silently_empty():
    got = first("FREQ=DAILY", dt.datetime(1, 1, 1, tzinfo=IST))
    assert [g.day for g in got] == [1, 2, 3]
    assert recur.RuleSet(dt.datetime(1, 1, 1, tzinfo=IST), "FREQ=DAILY").first(2) == got[:2]


def test_year_1_subdaily_east_of_utc_fails_cleanly():
    with pytest.raises(recur.RecurError):
        first("FREQ=HOURLY", dt.datetime(1, 1, 1, tzinfo=IST))


def test_week_that_starts_before_year_1():
    got = first("FREQ=WEEKLY;WKST=SU", dt.date(1, 1, 1))
    assert got == [dt.date(1, 1, 1), dt.date(1, 1, 8), dt.date(1, 1, 15)]
    assert recur.why("FREQ=WEEKLY;WKST=SU", dt.date(1, 1, 1), dt.date(1, 1, 8)).occurs


def test_last_week_of_year_9999_is_not_lost():
    got = list(recur.expand("FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR", dt.date(9999, 12, 27)))
    assert got == [dt.date(9999, 12, d) for d in (27, 28, 29, 30, 31)]


@pytest.mark.parametrize("rule", ["FREQ=WEEKLY;BYMONTHDAY=1",
                                  "FREQ=DAILY;COUNT=1;UNTIL=20270101T000000"])
def test_why_refuses_an_invalid_rule(rule):
    with pytest.raises(recur.ValidationError):
        recur.why(rule, START, dt.date(2026, 2, 2))


def test_why_far_away_date_gives_up_quickly_and_says_so():
    began = time.time()
    with pytest.raises(recur.BudgetExceededError):
        recur.why("FREQ=SECONDLY", START, dt.date(2027, 1, 1))
    assert time.time() - began < 20


def test_explain_byhour_does_not_invent_the_minute():
    text = recur.explain("FREQ=DAILY;BYHOUR=9,17")
    assert "09:00" not in text and "hour 9 and 17" in text


def test_explain_keeps_the_time_of_a_local_until():
    assert "12:00" in recur.explain("FREQ=HOURLY;UNTIL=20270101T120000")


# The list quoted in docs/COMPARISON.md: forbidden by RFC 5545 or impossible.
REFUSED = [
    "FREQ=DAILY;COUNT=3;UNTIL=20270101T000000", "FREQ=MONTHLY;BYWEEKNO=20",
    "FREQ=DAILY;BYYEARDAY=100", "FREQ=WEEKLY;BYMONTHDAY=1", "FREQ=WEEKLY;BYDAY=1MO",
    "FREQ=DAILY;BYSETPOS=1", "FREQ=DAILY;BYHOUR=25", "FREQ=YEARLY;BYMONTH=13",
    "FREQ=MONTHLY;BYDAY=0MO", "FREQ=DAILY;FOO=1", "FREQ=DAILY;FREQ=WEEKLY",
    "FREQ=DAILY;INTERVAL=0", "FREQ=MONTHLY;BYDAY=MO;BYSETPOS=0",
    "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=30"]


@pytest.mark.parametrize("rule", REFUSED)
def test_forbidden_or_impossible_rules_are_refused(rule):
    with pytest.raises(recur.RecurError):
        first(rule, START)
