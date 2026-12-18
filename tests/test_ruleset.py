import datetime as dt
from zoneinfo import ZoneInfo
import pytest
import recur
from recur import RuleSet

NY = ZoneInfo("America/New_York")


def at(y, m, d, h=9):
    return dt.datetime(y, m, d, h, tzinfo=NY)


def test_rfc_ex28_friday_13th_with_exdate_of_dtstart():
    rs = RuleSet(at(1997, 9, 2), "FREQ=MONTHLY;BYDAY=FR;BYMONTHDAY=13",
                 exdates=[at(1997, 9, 2)])
    got = rs.first(5)
    assert [(g.year, g.month, g.day) for g in got] == [
        (1998, 2, 13), (1998, 3, 13), (1998, 11, 13), (1999, 8, 13), (2000, 10, 13)]


def test_rdate_added_and_sorted_and_duplicates_once():
    rs = RuleSet(at(2026, 1, 1), "FREQ=WEEKLY;COUNT=3",
                 rdates=[at(2026, 1, 3), at(2026, 1, 8), at(2026, 1, 3)])
    assert [g.day for g in rs] == [1, 3, 8, 15]


def test_exdate_beats_rdate_and_rrule():
    rs = RuleSet(at(2026, 1, 1), "FREQ=DAILY;COUNT=3", rdates=[at(2026, 1, 9)],
                 exdates=[at(2026, 1, 2), at(2026, 1, 9)])
    assert [g.day for g in rs] == [1, 3]


def test_dtstart_not_synchronized_is_not_added_by_default():
    rs = RuleSet(at(2026, 1, 1), "FREQ=WEEKLY;BYDAY=WE;COUNT=2")  # Jan 1 2026 is Thursday
    assert [g.day for g in rs] == [7, 14]
    rs2 = RuleSet(at(2026, 1, 1), "FREQ=WEEKLY;BYDAY=WE;COUNT=2", include_dtstart=True)
    assert [g.day for g in rs2] == [1, 7, 14]


def test_between_and_contains():
    rs = RuleSet(at(2026, 1, 1), "FREQ=DAILY")
    assert [g.day for g in rs.between(at(2026, 1, 3), at(2026, 1, 5))] == [3, 4, 5]
    assert rs.contains(at(2026, 3, 1)) and not rs.contains(at(2026, 3, 1, 10))


def test_exdate_compared_by_instant_across_zones():
    utc = dt.timezone.utc
    rs = RuleSet(at(2026, 1, 1), "FREQ=DAILY;COUNT=2",
                 exdates=[dt.datetime(2026, 1, 1, 14, tzinfo=utc)])  # 09:00 EST
    assert [g.day for g in rs] == [2]


def test_kind_mismatch_rejected():
    with pytest.raises(recur.ValidationError):
        RuleSet(at(2026, 1, 1), "FREQ=DAILY", exdates=[dt.datetime(2026, 1, 2, 9)])
    with pytest.raises(recur.ValidationError):
        RuleSet(at(2026, 1, 1), "FREQ=DAILY", rdates=[dt.date(2026, 1, 2)])


def test_rdates_only_no_rule():
    rs = RuleSet(at(2026, 1, 1), None, rdates=[at(2026, 2, 1)], include_dtstart=True)
    assert [g.month for g in rs] == [1, 2]
