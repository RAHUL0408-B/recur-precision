"""Worked examples from RFC 5545 section 3.8.5.3 (all US Eastern, 09:00).

Expected dates are the ones the RFC lists. Open-ended examples are checked
on the prefix the RFC prints."""
import datetime as dt
from itertools import islice
from zoneinfo import ZoneInfo
import pytest
import recur

NY = ZoneInfo("America/New_York")


def D(text):
    """'1997-09-02 1997-09-03' -> list of 09:00 New York datetimes."""
    out = []
    for item in text.split():
        y, m, d = map(int, item.split("-"))
        out.append(dt.datetime(y, m, d, 9, 0, tzinfo=NY))
    return out


def run(rule, start, n=None):
    y, m, d = map(int, start.split("-"))
    it = recur.expand(recur.parse(rule), dt.datetime(y, m, d, 9, 0, tzinfo=NY))
    return list(islice(it, n)) if n else list(it)


FINITE = [  # (number, rule, dtstart, expected)
    (1, "FREQ=DAILY;COUNT=10", "1997-09-02",
     "1997-09-02 1997-09-03 1997-09-04 1997-09-05 1997-09-06 1997-09-07 "
     "1997-09-08 1997-09-09 1997-09-10 1997-09-11"),
    (4, "FREQ=DAILY;INTERVAL=10;COUNT=5", "1997-09-02",
     "1997-09-02 1997-09-12 1997-09-22 1997-10-02 1997-10-12"),
    (6, "FREQ=WEEKLY;COUNT=10", "1997-09-02",
     "1997-09-02 1997-09-09 1997-09-16 1997-09-23 1997-09-30 1997-10-07 "
     "1997-10-14 1997-10-21 1997-10-28 1997-11-04"),
    (9, "FREQ=WEEKLY;COUNT=10;WKST=SU;BYDAY=TU,TH", "1997-09-02",
     "1997-09-02 1997-09-04 1997-09-09 1997-09-11 1997-09-16 1997-09-18 "
     "1997-09-23 1997-09-25 1997-09-30 1997-10-02"),
    (9, "FREQ=WEEKLY;UNTIL=19971007T000000Z;WKST=SU;BYDAY=TU,TH", "1997-09-02",
     "1997-09-02 1997-09-04 1997-09-09 1997-09-11 1997-09-16 1997-09-18 "
     "1997-09-23 1997-09-25 1997-09-30 1997-10-02"),
    (10, "FREQ=WEEKLY;INTERVAL=2;UNTIL=19971224T000000Z;WKST=SU;BYDAY=MO,WE,FR",
     "1997-09-01",
     "1997-09-01 1997-09-03 1997-09-05 1997-09-15 1997-09-17 1997-09-19 "
     "1997-09-29 1997-10-01 1997-10-03 1997-10-13 1997-10-15 1997-10-17 "
     "1997-10-27 1997-10-29 1997-10-31 1997-11-10 1997-11-12 1997-11-14 "
     "1997-11-24 1997-11-26 1997-11-28 1997-12-08 1997-12-10 1997-12-12 "
     "1997-12-22"),
    (11, "FREQ=WEEKLY;INTERVAL=2;COUNT=8;WKST=SU;BYDAY=TU,TH", "1997-09-02",
     "1997-09-02 1997-09-04 1997-09-16 1997-09-18 1997-09-30 1997-10-02 "
     "1997-10-14 1997-10-16"),
    (12, "FREQ=MONTHLY;COUNT=10;BYDAY=1FR", "1997-09-05",
     "1997-09-05 1997-10-03 1997-11-07 1997-12-05 1998-01-02 1998-02-06 "
     "1998-03-06 1998-04-03 1998-05-01 1998-06-05"),
    (13, "FREQ=MONTHLY;UNTIL=19971224T000000Z;BYDAY=1FR", "1997-09-05",
     "1997-09-05 1997-10-03 1997-11-07 1997-12-05"),
    (14, "FREQ=MONTHLY;INTERVAL=2;COUNT=10;BYDAY=1SU,-1SU", "1997-09-07",
     "1997-09-07 1997-09-28 1997-11-02 1997-11-30 1998-01-04 1998-01-25 "
     "1998-03-01 1998-03-29 1998-05-03 1998-05-31"),
    (15, "FREQ=MONTHLY;COUNT=6;BYDAY=-2MO", "1997-09-22",
     "1997-09-22 1997-10-20 1997-11-17 1997-12-22 1998-01-19 1998-02-16"),
    (17, "FREQ=MONTHLY;COUNT=10;BYMONTHDAY=2,15", "1997-09-02",
     "1997-09-02 1997-09-15 1997-10-02 1997-10-15 1997-11-02 1997-11-15 "
     "1997-12-02 1997-12-15 1998-01-02 1998-01-15"),
    (18, "FREQ=MONTHLY;COUNT=10;BYMONTHDAY=1,-1", "1997-09-30",
     "1997-09-30 1997-10-01 1997-10-31 1997-11-01 1997-11-30 1997-12-01 "
     "1997-12-31 1998-01-01 1998-01-31 1998-02-01"),
    (19, "FREQ=MONTHLY;INTERVAL=18;COUNT=10;BYMONTHDAY=10,11,12,13,14,15",
     "1997-09-10",
     "1997-09-10 1997-09-11 1997-09-12 1997-09-13 1997-09-14 1997-09-15 "
     "1999-03-10 1999-03-11 1999-03-12 1999-03-13"),
    (21, "FREQ=YEARLY;COUNT=10;BYMONTH=6,7", "1997-06-10",
     "1997-06-10 1997-07-10 1998-06-10 1998-07-10 1999-06-10 1999-07-10 "
     "2000-06-10 2000-07-10 2001-06-10 2001-07-10"),
    (22, "FREQ=YEARLY;INTERVAL=2;COUNT=10;BYMONTH=1,2,3", "1997-03-10",
     "1997-03-10 1999-01-10 1999-02-10 1999-03-10 2001-01-10 2001-02-10 "
     "2001-03-10 2003-01-10 2003-02-10 2003-03-10"),
    (23, "FREQ=YEARLY;INTERVAL=3;COUNT=10;BYYEARDAY=1,100,200", "1997-01-01",
     "1997-01-01 1997-04-10 1997-07-19 2000-01-01 2000-04-09 2000-07-18 "
     "2003-01-01 2003-04-10 2003-07-19 2006-01-01"),
    (31, "FREQ=MONTHLY;COUNT=3;BYDAY=TU,WE,TH;BYSETPOS=3", "1997-09-04",
     "1997-09-04 1997-10-07 1997-11-06"),
    (37, "FREQ=WEEKLY;INTERVAL=2;COUNT=4;BYDAY=TU,SU;WKST=MO", "1997-08-05",
     "1997-08-05 1997-08-10 1997-08-19 1997-08-24"),
    (37, "FREQ=WEEKLY;INTERVAL=2;COUNT=4;BYDAY=TU,SU;WKST=SU", "1997-08-05",
     "1997-08-05 1997-08-17 1997-08-19 1997-08-31"),
]


@pytest.mark.parametrize("num,rule,start,expected", FINITE,
                         ids=[f"ex{n}-{r[:34]}" for n, r, _, _ in FINITE])
def test_finite_examples(num, rule, start, expected):
    assert run(rule, start) == D(expected)


PREFIX = [  # open-ended: the RFC prints the start of the series
    (3, "FREQ=DAILY;INTERVAL=2", "1997-09-02",
     "1997-09-02 1997-09-04 1997-09-06 1997-09-08 1997-09-10 1997-09-12"),
    (8, "FREQ=WEEKLY;INTERVAL=2;WKST=SU", "1997-09-02",
     "1997-09-02 1997-09-16 1997-09-30 1997-10-14 1997-10-28 1997-11-11 "
     "1997-11-25 1997-12-09 1997-12-23 1998-01-06 1998-01-20 1998-02-03"),
    (16, "FREQ=MONTHLY;BYMONTHDAY=-3", "1997-09-28",
     "1997-09-28 1997-10-29 1997-11-28 1997-12-29 1998-01-29 1998-02-26"),
    (20, "FREQ=MONTHLY;INTERVAL=2;BYDAY=TU", "1997-09-02",
     "1997-09-02 1997-09-09 1997-09-16 1997-09-23 1997-09-30 1997-11-04 "
     "1997-11-11 1997-11-18 1997-11-25 1998-01-06 1998-01-13 1998-01-20 "
     "1998-01-27 1998-03-03"),
    (24, "FREQ=YEARLY;BYDAY=20MO", "1997-05-19",
     "1997-05-19 1998-05-18 1999-05-17"),
    (25, "FREQ=YEARLY;BYWEEKNO=20;BYDAY=MO", "1997-05-12",
     "1997-05-12 1998-05-11 1999-05-17"),
    (26, "FREQ=YEARLY;BYMONTH=3;BYDAY=TH", "1997-03-13",
     "1997-03-13 1997-03-20 1997-03-27 1998-03-05 1998-03-12 1998-03-19 "
     "1998-03-26 1999-03-04 1999-03-11 1999-03-18 1999-03-25"),
    (27, "FREQ=YEARLY;BYDAY=TH;BYMONTH=6,7,8", "1997-06-05",
     "1997-06-05 1997-06-12 1997-06-19 1997-06-26 1997-07-03 1997-07-10 "
     "1997-07-17 1997-07-24 1997-07-31 1997-08-07 1997-08-14 1997-08-21 "
     "1997-08-28 1998-06-04"),
    (29, "FREQ=MONTHLY;BYDAY=SA;BYMONTHDAY=7,8,9,10,11,12,13", "1997-09-13",
     "1997-09-13 1997-10-11 1997-11-08 1997-12-13 1998-01-10 1998-02-07 "
     "1998-03-07"),
    (30, "FREQ=YEARLY;INTERVAL=4;BYMONTH=11;BYDAY=TU;BYMONTHDAY=2,3,4,5,6,7,8",
     "1996-11-05", "1996-11-05 2000-11-07 2004-11-02"),
    (32, "FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-2", "1997-09-29",
     "1997-09-29 1997-10-30 1997-11-27 1997-12-30 1998-01-29 1998-02-26 "
     "1998-03-30"),
]


@pytest.mark.parametrize("num,rule,start,expected", PREFIX,
                         ids=[f"ex{n}-{r[:34]}" for n, r, _, _ in PREFIX])
def test_prefix_examples(num, rule, start, expected):
    want = D(expected)
    assert run(rule, start, len(want)) == want


def test_ex2_daily_until_counts_113_days_across_dst():
    got = run("FREQ=DAILY;UNTIL=19971224T000000Z", "1997-09-02")
    assert len(got) == 113 and got[-1] == D("1997-12-23")[0]
    assert {g.hour for g in got} == {9}            # wall clock never drifts
    assert got[0].utcoffset() != got[-1].utcoffset()  # EDT -> EST


def test_ex5_every_day_of_january_three_years():
    got = run("FREQ=YEARLY;UNTIL=20000131T140000Z;BYMONTH=1;"
              "BYDAY=SU,MO,TU,WE,TH,FR,SA", "1998-01-01")
    assert len(got) == 93
    daily = run("FREQ=DAILY;UNTIL=20000131T140000Z;BYMONTH=1", "1998-01-01")
    assert got == daily


def test_ex7_weekly_until():
    got = run("FREQ=WEEKLY;UNTIL=19971224T000000Z", "1997-09-02")
    assert len(got) == 17 and got[-1] == D("1997-12-23")[0]


def test_ex38_invalid_dates_are_skipped_and_not_counted():
    start = dt.datetime(2007, 1, 15, 9, tzinfo=NY)
    got = list(recur.expand(recur.parse("FREQ=MONTHLY;BYMONTHDAY=15,30;COUNT=5"), start))
    assert [(g.month, g.day) for g in got] == [(1, 15), (1, 30), (2, 15), (3, 15), (3, 30)]
    assert got[2].utcoffset() == dt.timedelta(hours=-5) and got[3].utcoffset() == dt.timedelta(hours=-4)


def test_ex33_hourly_errata_3883_placeholder():
    # HOURLY examples need the stage-2 engine; see test_subdaily.py
    pass
