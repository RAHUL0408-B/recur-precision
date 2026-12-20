"""RFC 7529 (RSCALE). The calendar arithmetic is checked against month starts
taken from the ICU library inside Node.js (tests/icu_months.json)."""
import datetime as dt
import json
import pathlib
import random
from itertools import islice
from zoneinfo import ZoneInfo

import pytest

import recur
from recur import RecurError
from recur.rscale import CALENDARS

ICU = json.loads((pathlib.Path(__file__).parent / "icu_months.json").read_text())


def dates(rule, start, n=10):
    start = dt.datetime.strptime(start, "%Y%m%d").date()
    return [d.strftime("%Y%m%d") for d in islice(recur.expand(rule, start), n)]


@pytest.mark.parametrize("name", sorted(ICU))
def test_every_month_1900_to_2200_matches_icu(name):
    calendar = CALENDARS[name]
    first = dt.date.fromisoformat(ICU[name]["first"]).toordinal()
    lengths = [int(x) for x in ICU[name]["lengths"].split(",")]
    year, ours = calendar.year_of(first), []
    while len(ours) <= len(lengths) + 13:
        ours += [m for m in calendar.months(year) if m[1] >= first]
        year += 1
    expected = first
    for (code, start, length), icu_length in zip(ours, lengths):
        assert (start, length) == (expected, icu_length), (code, start)
        expected += icu_length


@pytest.mark.parametrize("rule, expected", [     # RFC 7529 section 4.3
    ("RSCALE=ETHIOPIC;FREQ=MONTHLY;BYMONTH=13",
     "20130906 20140906 20150906 20160906 20170906"),
    ("RSCALE=HEBREW;FREQ=YEARLY;BYMONTH=5L;BYMONTHDAY=8;SKIP=FORWARD",
     "20140208 20150227 20160217 20170306 20180223"),
    ("RSCALE=GREGORIAN;FREQ=YEARLY;SKIP=FORWARD",
     "20120229 20130301 20140301 20150301 20160229 20170301"),
])
def test_rfc_7529_examples(rule, expected):
    expected = expected.split()
    assert dates(rule, expected[0], len(expected)) == expected


def test_skip_choices():
    base = "RSCALE=GREGORIAN;FREQ=MONTHLY;BYMONTHDAY=31;COUNT=3;SKIP="
    assert dates(base + "OMIT", "20260131") == ["20260131", "20260331", "20260531"]
    assert dates(base + "BACKWARD", "20260131") == ["20260131", "20260228", "20260331"]
    assert dates(base + "FORWARD", "20260131") == ["20260131", "20260301", "20260331"]
    first = "RSCALE=GREGORIAN;FREQ=MONTHLY;BYMONTHDAY=-31;COUNT=3;SKIP="
    assert dates(first + "BACKWARD", "20260101") == ["20260101", "20260131", "20260301"]
    assert dates(first + "FORWARD", "20260101") == ["20260101", "20260201", "20260301"]


def test_skip_that_lands_on_a_real_date_counts_once():
    rule = "RSCALE=GREGORIAN;FREQ=MONTHLY;BYMONTHDAY=1,31;SKIP=FORWARD;COUNT=4"
    assert dates(rule, "20260101") == ["20260101", "20260131", "20260201", "20260301"]


def test_leap_month_without_skip_happens_only_in_leap_years():
    got = dates("RSCALE=HEBREW;FREQ=YEARLY;BYMONTH=5L;BYMONTHDAY=8", "20140208", 3)
    assert got[0] == "20140208" and [d[:4] for d in got[1:]] == ["2016", "2019"]


def found(rule, start):
    """The dates given before the series ends or is refused."""
    out = []
    try:
        for value in recur.expand(rule, start):
            out.append(value)
    except RecurError:
        pass
    return out


def test_gregorian_without_skip_equals_the_main_engine():
    rng = random.Random(7529)
    for _ in range(300):
        parts = [f"FREQ={rng.choice(['YEARLY', 'MONTHLY'])}",
                 f"INTERVAL={rng.randint(1, 5)}", "COUNT=12"]
        if rng.random() < 0.6:
            parts.append(f"BYMONTH={rng.randint(1, 12)},{rng.randint(1, 12)}")
        if rng.random() < 0.6:
            parts.append(f"BYMONTHDAY={rng.choice([1, 15, 28, 29, 30, -1, -2])},"
                         f"{rng.choice([2, 13, 31, -30])}")
        start = dt.date(2020, 1, 1) + dt.timedelta(days=rng.randrange(2000))
        plain = ";".join(parts)
        assert found("RSCALE=GREGORIAN;" + plain, start) == found(plain, start), \
            (plain, start)


def test_times_zones_and_until():
    start = dt.datetime(2026, 9, 12, 2, 30, tzinfo=ZoneInfo("Europe/Paris"))
    got = list(recur.expand(
        "RRULE:RSCALE=HEBREW;FREQ=YEARLY;UNTIL=20281231T000000Z", start))
    assert [(d.date().isoformat(), d.hour, d.minute) for d in got] == \
        [("2026-09-12", 2, 30), ("2027-10-02", 2, 30), ("2028-09-21", 2, 30)]


def test_explain_ruleset_and_calendar_file():
    rule = "RSCALE=HEBREW;FREQ=YEARLY;BYMONTH=5L;BYMONTHDAY=8;SKIP=FORWARD;COUNT=3"
    assert recur.explain(rule) == ("Every year of the Hebrew calendar in month 5L on "
                                   "day 8 of the month moving a missing date later "
                                   "for 3 occurrences.")
    start = dt.date(2014, 2, 8)
    series = recur.RuleSet(start, rule, exdates=[dt.date(2015, 2, 27)])
    assert list(series) == [start, dt.date(2016, 2, 17)]
    text = ("BEGIN:VCALENDAR\nBEGIN:VEVENT\nDTSTART;VALUE=DATE:20140208\n"
            f"RRULE:{rule}\nEND:VEVENT\nEND:VCALENDAR\n")
    assert len(recur.upcoming(text)[0][1]) == 3


@pytest.mark.parametrize("rule", [
    "RSCALE=CHINESE;FREQ=YEARLY",
    "RSCALE=HEBREW;FREQ=DAILY",
    "RSCALE=HEBREW;FREQ=YEARLY;BYDAY=MO",
    "RSCALE=HEBREW;FREQ=YEARLY;BYMONTH=13",
    "RSCALE=ISLAMIC-CIVIL;FREQ=YEARLY;BYMONTH=5L",
    "RSCALE=HEBREW;FREQ=YEARLY;SKIP=SIDEWAYS",
    "RSCALE=HEBREW;FREQ=YEARLY;RSCALE=HEBREW",
    "RSCALE=HEBREW;FREQ=YEARLY;COUNT=0",
    "FREQ=YEARLY;SKIP=FORWARD",
    "RSCALE=HEBREW",
])
def test_unsupported_is_refused(rule):
    with pytest.raises(RecurError):
        dates(rule, "20260101")


def test_impossible_and_extreme_rules_end():
    with pytest.raises(RecurError):
        dates("RSCALE=COPTIC;FREQ=YEARLY;BYMONTH=13;BYMONTHDAY=20", "20260101")
    assert dates("RSCALE=HEBREW;FREQ=YEARLY;INTERVAL=999999999", "20260101") \
        == ["20260101"]
    assert len(dates("RSCALE=ETHIOPIC;FREQ=MONTHLY", "99990101", 50)) == 12
    with pytest.raises(RecurError):
        dates("RSCALE=ISLAMIC-CIVIL;FREQ=YEARLY", "06000101")


def test_mutated_rules_only_raise_recur_errors():
    base = "RSCALE=HEBREW;FREQ=YEARLY;BYMONTH=5L;BYMONTHDAY=8;SKIP=FORWARD"
    rng = random.Random(5545)
    for _ in range(1000):
        chars = list(base)
        for _ in range(rng.randint(1, 4)):
            chars[rng.randrange(len(chars))] = rng.choice(";=,-0159LZ é")
        try:
            dates("".join(chars), "20260101", 5)
        except RecurError:
            pass
