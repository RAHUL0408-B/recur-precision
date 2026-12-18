import datetime as dt
import pytest
from recur import parse, ParseError, Freq, RecurError
from recur.model import WeekdayNum


def test_minimal():
    assert parse("FREQ=DAILY").freq is Freq.DAILY


def test_prefix_and_lowercase():
    assert parse("rrule:freq=weekly;byday=mo").by_day == (WeekdayNum(0),)


def test_all_parts():
    r = parse("FREQ=YEARLY;INTERVAL=2;COUNT=5;BYMONTH=1,2;BYWEEKNO=20;"
              "BYYEARDAY=1,-1;BYMONTHDAY=1,-1;BYDAY=1MO,-1FR;BYHOUR=8;"
              "BYMINUTE=30;BYSECOND=60;BYSETPOS=-1;WKST=SU")
    assert r.interval == 2 and r.count == 5 and r.wkst == 6
    assert r.by_day == (WeekdayNum(0, 1), WeekdayNum(4, -1))
    assert r.by_second == (60,)


def test_until_forms():
    assert parse("FREQ=DAILY;UNTIL=20261224").until == dt.date(2026, 12, 24)
    r = parse("FREQ=DAILY;UNTIL=20261224T000000Z")
    assert r.until == dt.datetime(2026, 12, 24) and r.until_is_utc
    assert not parse("FREQ=DAILY;UNTIL=20261224T010203").until_is_utc


def test_round_trip():
    text = "FREQ=MONTHLY;INTERVAL=2;BYDAY=1SU,-1SU;BYSETPOS=1"
    assert parse(parse(text).to_text()) == parse(text)


def test_duplicates_in_list_removed():
    assert parse("FREQ=DAILY;BYHOUR=1,1,2").by_hour == (1, 2)


@pytest.mark.parametrize("bad", [
    "", ";", "FREQ=DAILY;", ";FREQ=DAILY", "FREQ", "FREQ=", "=DAILY",
    "FREQ=DAILY;FREQ=WEEKLY", "FREQ=DAILY;FOO=1", "INTERVAL=2",
    "FREQ=FORTNIGHTLY", "FREQ=DAILY;COUNT=0", "FREQ=DAILY;COUNT=-1",
    "FREQ=DAILY;COUNT=abc", "FREQ=DAILY;COUNT=1.5", "FREQ=DAILY;COUNT=1e3",
    "FREQ=DAILY;COUNT=" + "9" * 10, "FREQ=DAILY;INTERVAL=0",
    "FREQ=DAILY;COUNT=\u0663",            # Arabic-Indic digit
    "FREQ=DAILY;COUNT=\uff11",            # full-width digit
    "FREQ=DAILY; COUNT=1", "FREQ=DAILY ;COUNT=1", "FREQ=DAILY\n",
    "FREQ=DAILY\x00", "FREQ=DAILY;BYHOUR=24", "FREQ=DAILY;BYHOUR=-1",
    "FREQ=DAILY;BYMINUTE=60", "FREQ=DAILY;BYSECOND=61",
    "FREQ=MONTHLY;BYMONTHDAY=0", "FREQ=MONTHLY;BYMONTHDAY=32",
    "FREQ=MONTHLY;BYMONTHDAY=-32", "FREQ=YEARLY;BYYEARDAY=367",
    "FREQ=YEARLY;BYYEARDAY=0", "FREQ=YEARLY;BYWEEKNO=54",
    "FREQ=YEARLY;BYMONTH=0", "FREQ=YEARLY;BYMONTH=13", "FREQ=YEARLY;BYMONTH=-1",
    "FREQ=MONTHLY;BYDAY=0MO", "FREQ=MONTHLY;BYDAY=54MO", "FREQ=MONTHLY;BYDAY=XX",
    "FREQ=MONTHLY;BYDAY=", "FREQ=MONTHLY;BYDAY=1", "FREQ=MONTHLY;BYDAY=MO,,TU",
    "FREQ=WEEKLY;WKST=XX", "FREQ=DAILY;BYSETPOS=0", "FREQ=DAILY;BYSETPOS=367",
    "FREQ=DAILY;UNTIL=20261324", "FREQ=DAILY;UNTIL=20260230",
    "FREQ=DAILY;UNTIL=00000101", "FREQ=DAILY;UNTIL=2026", "FREQ=DAILY;UNTIL=",
    "FREQ=DAILY;UNTIL=20261224T250000Z", "FREQ=DAILY;UNTIL=20261224T0000Z",
    "FREQ=DAILY;UNTIL=20261224t000000zz",
    "FREQ=DAILY;" + "A" * 5000, "../../etc/passwd", "FREQ=DAILY\u202e",
])
def test_bad_input_raises_parse_error(bad):
    with pytest.raises(ParseError):
        parse(bad)


@pytest.mark.parametrize("bad", [None, 5, b"FREQ=DAILY", ["FREQ=DAILY"]])
def test_non_string_raises_recur_error(bad):
    with pytest.raises(RecurError):
        parse(bad)


def test_error_has_position_and_hint():
    with pytest.raises(ParseError) as e:
        parse("FREQ=DAILY;BYMONTHDAY=0")
    assert e.value.position == 11 and "BYMONTHDAY" in str(e.value)
