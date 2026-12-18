import datetime as dt
from itertools import islice
from zoneinfo import ZoneInfo
import pytest
import recur

NY = ZoneInfo("America/New_York")


def gen(rule, start, n=None):
    it = recur.expand(recur.parse(rule), start)
    return list(islice(it, n)) if n else list(it)


def hm(xs):
    return [x.strftime("%H:%M") for x in xs]


S = dt.datetime(1997, 9, 2, 9, tzinfo=NY)


def test_rfc_ex33_hourly_corrected_until_matches_rfc_listing():
    got = gen("FREQ=HOURLY;INTERVAL=3;UNTIL=19970902T210000Z", S)
    assert hm(got) == ["09:00", "12:00", "15:00"]


def test_rfc_ex33_erratum_3883_printed_until_is_too_early():
    """The RFC prints UNTIL=...170000Z (13:00 EDT): that cuts off 15:00, which
    the RFC itself lists. Erratum 3883 is therefore right."""
    got = gen("FREQ=HOURLY;INTERVAL=3;UNTIL=19970902T170000Z", S)
    assert hm(got) == ["09:00", "12:00"]


def test_rfc_ex34_every_15_minutes():
    assert hm(gen("FREQ=MINUTELY;INTERVAL=15;COUNT=6", S)) == [
        "09:00", "09:15", "09:30", "09:45", "10:00", "10:15"]


def test_rfc_ex35_every_90_minutes():
    assert hm(gen("FREQ=MINUTELY;INTERVAL=90;COUNT=4", S)) == [
        "09:00", "10:30", "12:00", "13:30"]


def test_rfc_ex36_both_forms_give_every_20_minutes_9_to_5():
    want = [f"{h:02d}:{m:02d}" for h in range(9, 17) for m in (0, 20, 40)]
    a = gen("FREQ=DAILY;BYHOUR=9,10,11,12,13,14,15,16;BYMINUTE=0,20,40", S, 24)
    b = gen("FREQ=MINUTELY;INTERVAL=20;BYHOUR=9,10,11,12,13,14,15,16", S, 24)
    assert hm(a) == want and hm(b) == want
    assert a == b
    assert gen("FREQ=DAILY;BYHOUR=9,10,11,12,13,14,15,16;BYMINUTE=0,20,40", S, 25)[24].day == 3


def test_hourly_spring_forward_steps_in_real_time():
    got = gen("FREQ=HOURLY;COUNT=4", dt.datetime(2007, 3, 11, 0, 30, tzinfo=NY))
    assert hm(got) == ["00:30", "01:30", "03:30", "04:30"]
    assert len({g.astimezone(dt.timezone.utc) for g in got}) == 4


def test_hourly_fall_back_visits_both_1_30_once_each():
    got = gen("FREQ=HOURLY;COUNT=4", dt.datetime(2007, 11, 4, 0, 30, tzinfo=NY))
    assert hm(got) == ["00:30", "01:30", "01:30", "02:30"]
    assert [g.utcoffset().total_seconds() / 3600 for g in got] == [-4, -4, -5, -5]


def test_hourly_byminute_expands():
    got = gen("FREQ=HOURLY;BYMINUTE=0,30;COUNT=4", dt.datetime(2026, 1, 1, 9, 0))
    assert hm(got) == ["09:00", "09:30", "10:00", "10:30"]


def test_minutely_bysecond_expands():
    got = gen("FREQ=MINUTELY;BYSECOND=0,30;COUNT=4", dt.datetime(2026, 1, 1, 9, 0))
    assert [g.strftime("%M:%S") for g in got] == ["00:00", "00:30", "01:00", "01:30"]


def test_secondly_limit_by_second():
    got = gen("FREQ=SECONDLY;BYSECOND=0,15,30,45;COUNT=5", dt.datetime(2026, 1, 1, 9, 0, 0))
    assert [g.strftime("%M:%S") for g in got] == ["00:00", "00:15", "00:30", "00:45", "01:00"]


def test_hourly_limited_by_day_and_month():
    got = gen("FREQ=HOURLY;BYDAY=MO;BYHOUR=9,17;BYMONTH=1;COUNT=4",
              dt.datetime(2026, 1, 1, 9, 0))
    assert [(g.day, g.hour) for g in got] == [(5, 9), (5, 17), (12, 9), (12, 17)]


def test_hourly_bysetpos_last_of_each_hour_period():
    got = gen("FREQ=HOURLY;BYMINUTE=10,20,30;BYSETPOS=-1;COUNT=3", dt.datetime(2026, 1, 1, 9, 0))
    assert hm(got) == ["09:30", "10:30", "11:30"]


def test_leap_second_value_60_is_accepted_as_59():
    got = gen("FREQ=MINUTELY;BYSECOND=60;COUNT=2", dt.datetime(2026, 1, 1, 9, 0))
    assert [g.second for g in got] == [59, 59]


def test_secondly_impossible_limits_end_with_budget_error():
    with pytest.raises(recur.BudgetExceededError):
        list(recur.expand(recur.parse("FREQ=SECONDLY;BYMONTH=6"),
                          dt.datetime(2026, 1, 1), budget=recur.Budget(20000)))


def test_date_start_rejected_for_subdaily():
    with pytest.raises(recur.ValidationError):
        list(recur.expand("FREQ=HOURLY", dt.date(2026, 1, 1)))
