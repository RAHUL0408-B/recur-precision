"""Worked examples from RFC 5545 section 3.8.5.3 (tables live in recur._vectors)."""
import datetime as dt
import pytest
import recur
from recur._vectors import D, FINITE, PREFIX, NY, run


@pytest.mark.parametrize("num,rule,start,expected", FINITE,
                         ids=[f"ex{n}-{r[:34]}" for n, r, _, _ in FINITE])
def test_finite_examples(num, rule, start, expected):
    assert run(rule, start) == D(expected)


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
