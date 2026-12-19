import datetime as dt
from zoneinfo import ZoneInfo
import pytest
import recur
from recur.zones import get_zone, resolve_local

NY = ZoneInfo("America/New_York")


def gen(rule, start, **kw):
    return list(recur.expand(recur.parse(rule), start, **kw))


def test_gap_uses_pre_gap_offset_and_does_not_drift():
    start = dt.datetime(2007, 3, 9, 2, 30, tzinfo=NY)
    got = gen("FREQ=DAILY;COUNT=5", start)
    assert [g.day for g in got] == [9, 10, 11, 12, 13]
    assert (got[2].hour, got[2].minute, got[2].utcoffset()) == (3, 30, dt.timedelta(hours=-4))
    assert got[3].hour == 2 and got[3].minute == 30  # back to 02:30, no drift
    assert got[4].hour == 2


def test_rfc_gap_example():
    got = resolve_local(dt.datetime(2007, 3, 11, 2, 30), NY)
    assert (got.hour, got.minute, got.utcoffset()) == (3, 30, dt.timedelta(hours=-4))


def test_rfc_overlap_example_first_occurrence():
    got = resolve_local(dt.datetime(2007, 11, 4, 1, 30), NY)
    assert got.utcoffset() == dt.timedelta(hours=-4)  # EDT, the first 01:30


def test_overlap_daily_each_day_one_occurrence():
    got = gen("FREQ=DAILY;COUNT=4", dt.datetime(2007, 11, 2, 1, 30, tzinfo=NY))
    assert [g.day for g in got] == [2, 3, 4, 5]
    assert got[2].utcoffset() == dt.timedelta(hours=-4)
    assert got[3].utcoffset() == dt.timedelta(hours=-5)


def test_half_hour_dst_zone_lord_howe():
    z = ZoneInfo("Australia/Lord_Howe")
    got = gen("FREQ=DAILY;COUNT=4", dt.datetime(2023, 9, 29, 2, 15, tzinfo=z))
    assert [g.day for g in got] == [29, 30, 1, 2]
    assert len({g for g in got}) == 4
    assert got[3].hour == 2 and got[3].minute == 15


def test_zone_without_dst_never_shifts():
    z = ZoneInfo("Asia/Kolkata")
    got = gen("FREQ=MONTHLY;COUNT=24", dt.datetime(2026, 1, 31, 9, 0, tzinfo=z))
    assert {g.utcoffset() for g in got} == {dt.timedelta(hours=5, minutes=30)}
    assert {g.hour for g in got} == {9}


def test_skipped_day_samoa_2011_no_duplicates_and_increasing():
    z = ZoneInfo("Pacific/Apia")
    got = gen("FREQ=DAILY;COUNT=6", dt.datetime(2011, 12, 28, 9, 0, tzinfo=z))
    instants = [g.astimezone(dt.timezone.utc) for g in got]
    assert instants == sorted(set(instants)) and len(got) == 6
    assert dt.date(2011, 12, 30) not in {g.date() for g in got}


def test_until_utc_with_zoned_start():
    start = dt.datetime(2026, 11, 1, 1, 30, tzinfo=NY)
    got = gen("FREQ=DAILY;UNTIL=20261103T063000Z", start)  # 01:30 EST on 3rd
    assert got[-1].day == 3 and got[-1].utcoffset() == dt.timedelta(hours=-5)


def test_until_inclusive():
    got = gen("FREQ=DAILY;UNTIL=20260103T090000Z",
              dt.datetime(2026, 1, 1, 9, tzinfo=dt.timezone.utc))
    assert [g.day for g in got] == [1, 2, 3]


def test_tz_argument_attaches_zone_to_naive_start():
    got = gen("FREQ=DAILY;COUNT=2", dt.datetime(2026, 1, 1, 9), tz=NY)
    assert got[0].tzinfo is NY


def test_floating_stays_naive_and_ignores_dst():
    got = gen("FREQ=DAILY;COUNT=3", dt.datetime(2007, 3, 10, 2, 30))
    assert all(g.tzinfo is None for g in got) and [g.hour for g in got] == [2, 2, 2]


def test_date_start_yields_dates():
    got = gen("FREQ=MONTHLY;COUNT=3", dt.date(2026, 1, 31))
    assert got == [dt.date(2026, 1, 31), dt.date(2026, 3, 31), dt.date(2026, 5, 31)]


@pytest.mark.parametrize("rule,start,why", [
    ("FREQ=DAILY;UNTIL=20260103T000000Z", dt.datetime(2026, 1, 1, 9), "floating needs floating UNTIL"),
    ("FREQ=DAILY;UNTIL=20260103T000000", dt.datetime(2026, 1, 1, 9, tzinfo=NY), "zoned needs UTC UNTIL"),
    ("FREQ=DAILY;UNTIL=20260103", dt.datetime(2026, 1, 1, 9), "date UNTIL with time start"),
    ("FREQ=DAILY;UNTIL=20260103T000000Z", dt.date(2026, 1, 1), "datetime UNTIL with date start"),
    ("FREQ=DAILY;BYHOUR=9", dt.date(2026, 1, 1), "time part with date start"),
])
def test_until_and_date_type_mismatches_rejected(rule, start, why):
    with pytest.raises(recur.ValidationError):
        gen(rule, start)


@pytest.mark.parametrize("name", ["Mars/Phobos", "../../etc/passwd", "", "A" * 200,
                                  "America/New_York\x00", "America\\New_York", None, 5])
def test_bad_zone_names(name):
    with pytest.raises(recur.ZoneError):
        get_zone(name)


def test_good_zone_names():
    assert get_zone("America/New_York").key == "America/New_York"
    assert get_zone("UTC") is dt.timezone.utc


def test_year_9999_ends_cleanly():
    got = gen("FREQ=YEARLY", dt.datetime(9998, 6, 1, 9, tzinfo=NY))
    assert [g.year for g in got] == [9998, 9999]


def test_year_1_start_works():
    got = gen("FREQ=YEARLY;COUNT=2", dt.datetime(1, 1, 1, 0, 0))
    assert [g.year for g in got] == [1, 2]


def _check_every_zone(days, times):
    import itertools
    import zoneinfo
    from recur.zones import instant
    for name in sorted(zoneinfo.available_timezones()):
        z = zoneinfo.ZoneInfo(name)
        for hh, mm in times:
            start = dt.datetime(2023, 1, 1, hh, mm, tzinfo=z)
            out = list(itertools.islice(recur.expand("FREQ=DAILY", start), days))
            assert len(out) == days, name
            prev = None
            for o in out:
                i = instant(o)
                assert prev is None or i > prev, (name, o)
                prev = i
                if (o.hour, o.minute) != (hh, mm):
                    # only allowed when that wall time does not exist (a gap)
                    want = dt.datetime(o.year, o.month, o.day, hh, mm)
                    back = want.replace(tzinfo=z).astimezone(
                        dt.timezone.utc).astimezone(z).replace(tzinfo=None)
                    assert back != want, ("drift", name, o)


def test_every_iana_zone_daily_never_drifts_or_repeats():
    _check_every_zone(400, [(2, 30)])


@pytest.mark.slow
def test_every_iana_zone_daily_two_years_two_times():
    _check_every_zone(800, [(2, 30), (0, 0)])
