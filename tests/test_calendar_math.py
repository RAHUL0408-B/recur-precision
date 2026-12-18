import datetime as dt
import pytest
from recur.calendar_math import (days_in_month, is_leap, position_in_month,
                                 position_in_year, week_info, weeks_in_year,
                                 year_day_numbers)


def test_week_numbers_match_python_isocalendar_every_day_1900_to_2100():
    """ISO 8601 weeks = WKST Monday. Python computes them independently."""
    d = dt.date(1900, 1, 1)
    while d.year <= 2100:
        iso = d.isocalendar()
        got = week_info(d, 0)
        assert got[:2] == (iso[0], iso[1]), d
        assert got[2] == (52 if dt.date(iso[0], 12, 28).isocalendar()[1] == 52 else
                          dt.date(iso[0], 12, 28).isocalendar()[1]), d
        d += dt.timedelta(days=1)


def test_week_53_years_for_monday_weeks():
    assert [y for y in range(2015, 2035) if weeks_in_year(y, 0) == 53] == [2015, 2020, 2026, 2032]


def test_sunday_week_start_changes_week_one():
    # Sunday 2021-01-03: with Monday weeks only 3 of its week's days are in 2021,
    # so it is week 53 of 2020; with Sunday weeks all 7 are, so it is week 1 of 2021
    assert week_info(dt.date(2021, 1, 3), 0)[:2] == (2020, 53)
    assert week_info(dt.date(2021, 1, 3), 6)[:2] == (2021, 1)


def test_week_math_works_at_both_ends_of_the_calendar():
    assert week_info(dt.date(9999, 12, 31), 0)[0] in (9999, 10000)
    assert week_info(dt.date(1, 1, 1), 0)[1] >= 1
    assert weeks_in_year(9999, 0) in (52, 53)


@pytest.mark.parametrize("year,leap", [(1900, False), (2000, True), (2100, False),
                                       (2024, True), (2023, False), (4, True), (1, False)])
def test_leap_years(year, leap):
    assert is_leap(year) is leap
    assert days_in_month(year, 2) == (29 if leap else 28)


def test_positions_in_month_and_year():
    assert position_in_month(dt.date(2026, 1, 30)) == (5, -1)   # last Friday
    assert position_in_month(dt.date(2026, 2, 6)) == (1, -4)
    assert position_in_year(dt.date(2026, 12, 31)) == (53, -1)
    assert year_day_numbers(dt.date(2024, 12, 31)) == (366, -1)
    assert year_day_numbers(dt.date(2023, 12, 31)) == (365, -1)
