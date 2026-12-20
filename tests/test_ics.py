import datetime as dt
import io
import random
from itertools import islice
from zoneinfo import ZoneInfo

import pytest

import recur
from recur import RecurError, ValidationError, ZoneError, read_calendar, upcoming
from recur.cli import main

NEW_YORK = ZoneInfo("America/New_York")

# US Eastern under the name Outlook uses, which is not an IANA zone name.
EASTERN = """BEGIN:VTIMEZONE
TZID:Eastern Standard Time
BEGIN:STANDARD
DTSTART:20071104T020000
RRULE:FREQ=YEARLY;BYMONTH=11;BYDAY=1SU
TZOFFSETFROM:-0400
TZOFFSETTO:-0500
END:STANDARD
BEGIN:DAYLIGHT
DTSTART:20070311T020000
RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=2SU
TZOFFSETFROM:-0500
TZOFFSETTO:-0400
END:DAYLIGHT
END:VTIMEZONE
"""


def cal(*events, zones=""):
    body = "".join(f"BEGIN:VEVENT\n{e.strip()}\nEND:VEVENT\n" for e in events)
    return f"BEGIN:VCALENDAR\nVERSION:2.0\n{zones}{body}END:VCALENDAR\n"


def days(series, n=10):
    return [x.strftime("%m-%d %H:%M") for x in islice(series, n)]


def only(text):
    (series,) = read_calendar(text)
    return series


DAILY = """UID:a
SUMMARY:Stand-up
DTSTART:20261221T090000
RRULE:FREQ=DAILY;COUNT=4"""


def test_one_repeating_event():
    series = only(cal(DAILY))
    assert series.summary == "Stand-up"
    assert days(series) == ["12-21 09:00", "12-22 09:00", "12-23 09:00", "12-24 09:00"]


def test_event_without_rule_happens_once_and_rdate_adds():
    text = cal("UID:a\nDTSTART:20261221T090000\nRDATE:20261225T100000")
    assert days(only(text)) == ["12-21 09:00", "12-25 10:00"]


def test_exdate_moved_and_cancelled_occurrences():
    text = cal(
        DAILY + "\nEXDATE:20261222T090000",
        "UID:a\nRECURRENCE-ID:20261223T090000\nDTSTART:20261227T120000",
        "UID:a\nRECURRENCE-ID:20261224T090000\nSTATUS:CANCELLED\nDTSTART:20261224T090000")
    assert days(only(text)) == ["12-21 09:00", "12-27 12:00"]


def test_override_may_come_before_its_event_and_without_it():
    moved = "UID:a\nRECURRENCE-ID:20261221T090000\nDTSTART:20261221T083000"
    assert days(only(cal(moved, DAILY)))[0] == "12-21 08:30"
    assert days(only(cal(moved))) == ["12-21 08:30"]


def test_cancelled_event_has_no_dates():
    series = only(cal(DAILY + "\nSTATUS:CANCELLED"))
    assert series.cancelled and list(series) == []


def test_all_day_events():
    series = only(cal("UID:a\nDTSTART;VALUE=DATE:20261224\nRRULE:FREQ=YEARLY;COUNT=2"))
    assert list(series) == [dt.date(2026, 12, 24), dt.date(2027, 12, 24)]


def test_folded_lines_quoted_parameters_and_alarms():
    text = cal('UID:a\nSUMMARY;ALTREP="http://x:1;y":Plan\n ning\\, part 2\n'
               "DTSTART:20261221T090000\n"
               "BEGIN:VALARM\nTRIGGER:-PT15M\nDTSTART:19990101T000000\nEND:VALARM")
    series = only(text.replace("\n", "\r\n"))
    assert series.summary == "Planning, part 2"
    assert days(series) == ["12-21 09:00"]


def test_iana_tzid_needs_no_vtimezone():
    series = only(cal("UID:a\nDTSTART;TZID=America/New_York:20261030T013000\n"
                      "RRULE:FREQ=DAILY;COUNT=4"))
    assert [x.utcoffset().total_seconds() / 3600 for x in series] == [-4, -4, -4, -5]


@pytest.mark.parametrize("rule, start", [
    ("FREQ=DAILY;COUNT=800", "20260101T023000"),
    ("FREQ=WEEKLY;BYDAY=SU;COUNT=300", "20260101T013000"),
    ("FREQ=HOURLY;COUNT=200", "20260307T220000"),
    ("FREQ=HOURLY;COUNT=200", "20261031T220000"),
    ("FREQ=MINUTELY;INTERVAL=30;COUNT=400", "20261031T200000"),
    ("FREQ=DAILY;UNTIL=20270315T070000Z", "20261001T030000"),
])
def test_custom_zone_agrees_with_the_iana_database(rule, start):
    event = f"UID:a\nDTSTART;TZID=%s:{start}\nRRULE:{rule}"
    custom = only(cal(event % "Eastern Standard Time", zones=EASTERN))
    iana = only(cal(event % "America/New_York"))
    got = [(x.replace(tzinfo=None), x.utcoffset()) for x in custom]
    assert got == [(x.replace(tzinfo=None), x.utcoffset()) for x in iana]


def test_custom_zone_converts_every_quarter_hour_like_iana():
    series = only(cal("UID:a\nDTSTART;TZID=Eastern Standard Time:20260101T000000",
                      zones=EASTERN))
    custom = next(iter(series)).tzinfo
    utc = ZoneInfo("UTC")
    for first in (dt.datetime(2026, 3, 7), dt.datetime(2026, 10, 31)):
        for step in range(3 * 24 * 4):
            moment = first.replace(tzinfo=utc) + dt.timedelta(minutes=15 * step)
            a, b = moment.astimezone(custom), moment.astimezone(NEW_YORK)
            assert (a.replace(tzinfo=None), a.fold, a.utcoffset()) == \
                   (b.replace(tzinfo=None), b.fold, b.utcoffset()), moment
            for fold in (0, 1):
                wall = first + dt.timedelta(minutes=15 * step)
                assert wall.replace(tzinfo=custom, fold=fold).utcoffset() == \
                       wall.replace(tzinfo=NEW_YORK, fold=fold).utcoffset(), wall


def test_zone_with_fixed_offset_and_rdate_changes():
    zone = ("BEGIN:VTIMEZONE\nTZID:Office\nBEGIN:STANDARD\nDTSTART:19700101T000000\n"
            "RDATE:20260601T000000\nTZOFFSETFROM:+0530\nTZOFFSETTO:+0545\n"
            "END:STANDARD\nEND:VTIMEZONE\n")
    series = only(cal("UID:a\nDTSTART;TZID=Office:20261221T090000", zones=zone))
    assert next(iter(series)).utcoffset() == dt.timedelta(hours=5, minutes=45)


@pytest.mark.parametrize("text, message", [
    ("hello", "no ':'"),
    ("A:b", "not a calendar"),
    ("BEGIN:VCALENDAR\n", "never closed"),
    ("BEGIN:VCALENDAR\nEND:VEVENT\n", "does not match"),
    (cal(), "no VEVENT"),
    (cal("UID:a"), "without DTSTART"),
    (cal(DAILY, DAILY), "share the UID"),
    (cal(DAILY + "\nEXRULE:FREQ=DAILY"), "EXRULE"),
    (cal(DAILY + "\nRRULE:FREQ=DAILY"), "more than once"),
    (cal("UID:a\nDTSTART:20261221T090000\nRDATE;VALUE=PERIOD:20261222T090000"),
     "start/end"),
    (cal(DAILY + "\nEXDATE;VALUE=PERIOD:20261221T090000/PT1H"), "PERIOD"),
    (cal(DAILY, "UID:a\nRECURRENCE-ID;RANGE=THISANDPRIOR:20261222T090000"), "RANGE"),
    (cal("UID:a\nRECURRENCE-ID;RANGE=THISANDFUTURE:20261222T090000"), "needs the event"),
    (cal(DAILY, "UID:a\nRECURRENCE-ID;RANGE=THISANDFUTURE:20261222T090000\n"
         "DTSTART:20290101T090000"), "more than a year"),
    (cal(DAILY, "UID:a\nRECURRENCE-ID;VALUE=DATE:20261222"), "same kind"),
    (cal("UID:a\nRECURRENCE-ID;VALUE=DATE:20261222",
         "UID:a\nRECURRENCE-ID:20261223T090000"), "same kind"),
    (cal(DAILY, "UID:a\nRECURRENCE-ID:20261222T090000",
         "UID:a\nRECURRENCE-ID:20261222T090000"), "two changes"),
    (cal("UID:a\nDTSTART;TZID=Nowhere:20261221T090000"), "no VTIMEZONE"),
    (cal("UID:a\nDTSTART;TZID=Europe/Paris:20261221T090000Z"), "cannot be combined"),
    (cal("UID:a\nDTSTART:20261332T090000"), "not a real date"),
    (cal(DAILY + ";RSCALE=CHINESE"), "Gregorian"),
    (cal(DAILY, zones=EASTERN.replace("-0400", "-4")), "offset"),
    (cal(DAILY, zones=EASTERN.replace("FREQ=YEARLY", "FREQ=DAILY")), "YEARLY"),
    (cal(DAILY, zones="BEGIN:VTIMEZONE\nTZID:x\nEND:VTIMEZONE\n"), "STANDARD"),
])
def test_bad_input_is_refused_with_a_reason(text, message):
    with pytest.raises(RecurError) as error:
        upcoming(text)
    shown = str(error.value) + str(getattr(error.value, "hint", "") or "")
    assert message in shown


def test_error_position_points_at_the_value():
    with pytest.raises(RecurError) as error:
        read_calendar(cal("UID:a\nDTSTART:nonsense"))
    assert error.value.source == "DTSTART:nonsense"
    assert error.value.position == len("DTSTART:")


@pytest.mark.parametrize("error, text", [
    (ValidationError, cal(DAILY.replace("COUNT=4", "BYMONTHDAY=30;BYMONTH=2"))),
    (ZoneError, cal("UID:a\nDTSTART;TZID=../../etc/passwd:20261221T090000")),
])
def test_error_types(error, text):
    with pytest.raises(error):
        read_calendar(text)


def test_size_limits():
    with pytest.raises(RecurError):
        read_calendar("A:b\n" * 200_000)
    with pytest.raises(RecurError):
        read_calendar(cal(*[f"UID:{i}\nDTSTART:20261221T090000" for i in range(501)]))
    with pytest.raises(RecurError):
        read_calendar(cal(DAILY, zones=EASTERN * 51))


def test_mutated_calendars_only_raise_recur_errors():
    base = cal(
        "UID:a\nDTSTART;TZID=Eastern Standard Time:20261030T013000\n"
        "RRULE:FREQ=DAILY;COUNT=5\nEXDATE;TZID=Eastern Standard Time:20261031T013000",
        "UID:a\nRECURRENCE-ID;TZID=Eastern Standard Time:20261101T013000\n"
        "DTSTART:20261101T120000Z", zones=EASTERN)
    assert len(upcoming(base)[0][1]) == 4
    rng = random.Random(5545)
    for _ in range(1500):
        chars = list(base)
        for _ in range(rng.randint(1, 6)):
            at = rng.randrange(len(chars))
            chars[at] = rng.choice(['', ':', ';', '=', '"', '\n', '0', '9', 'Z', 'T',
                                    '-', '+', '\0', 'é', chars[at] * 3])
        try:
            upcoming("".join(chars), limit=5)
        except RecurError:
            pass


def run(args):
    out = io.StringIO()
    return main(args, out), out.getvalue()


def test_cli_reads_a_file(tmp_path):
    path = tmp_path / "c.ics"
    path.write_bytes(("\ufeff" + cal(DAILY.replace("Stand-up", "Café\x1b[2J"))
                      ).replace("\n", "\r\n").encode("utf-8"))
    code, out = run(["ics", str(path), "--limit", "2"])
    assert code == 0
    assert out.splitlines() == ["Caf\\xe9 [2J", "  Mon 2026-12-21 09:00:00",
                                "  Tue 2026-12-22 09:00:00"]


def test_cli_reads_standard_input(monkeypatch):
    monkeypatch.setattr("sys.stdin", io.StringIO(cal(DAILY + "\nSTATUS:CANCELLED")))
    code, out = run(["ics", "-"])
    assert code == 0 and out.strip() == "Stand-up  (cancelled)"


def test_cli_reports_unreadable_and_bad_files(tmp_path, capsys):
    assert run(["ics", str(tmp_path / "missing.ics")])[0] != 0
    assert "cannot read" in capsys.readouterr().err
    binary = tmp_path / "b.ics"
    binary.write_bytes(b"\xff\xfe\x00")
    assert run(["ics", str(binary)])[0] != 0


def test_public_names():
    assert recur.read_calendar is read_calendar


def change(rid, start=None, future=True, extra=""):
    span = ";RANGE=THISANDFUTURE" if future else ""
    lines = f"UID:a\nRECURRENCE-ID{span}:{rid}"
    if start:
        lines += f"\nDTSTART:{start}"
    return lines + extra


def test_this_and_future_moves_later_dates():
    text = cal(DAILY, change("20261223T090000", "20261223T103000"))
    assert days(only(text)) == ["12-21 09:00", "12-22 09:00", "12-23 10:30", "12-24 10:30"]


def test_this_and_future_cancel_ends_an_endless_series():
    text = cal(DAILY.replace(";COUNT=4", ""),
               change("20261223T090000", extra="\nSTATUS:CANCELLED"))
    assert days(only(text), 50) == ["12-21 09:00", "12-22 09:00"]


def test_later_change_wins_and_single_change_wins_over_range():
    text = cal(DAILY.replace("COUNT=4", "COUNT=6"),
               change("20261222T090000", "20261222T100000"),
               change("20261225T090000", "20261225T110000"),
               change("20261223T090000", "20261223T150000", future=False))
    assert days(only(text)) == ["12-21 09:00", "12-22 10:00", "12-23 15:00",
                                "12-24 10:00", "12-25 11:00", "12-26 11:00"]


def test_moving_backwards_still_gives_sorted_dates():
    text = cal(DAILY.replace("COUNT=4", "COUNT=8"),
               change("20261226T090000", "20261220T080000"))
    got = days(only(text), 20)
    assert got == sorted(got) and got[0] == "12-20 08:00" and len(got) == 8


def test_this_and_future_keeps_the_wall_clock_across_a_clock_change():
    start = "TZID=Europe/Paris:202703"
    text = cal(f"UID:a\nDTSTART;{start}26T090000\nRRULE:FREQ=DAILY;COUNT=4",
               f"UID:a\nRECURRENCE-ID;RANGE=THISANDFUTURE;{start}27T090000\n"
               f"DTSTART;{start}27T100000")
    got = [(x.hour, x.utcoffset().seconds // 3600) for x in only(text)]
    assert got == [(9, 1), (10, 1), (10, 2), (10, 2)]


def test_this_and_future_matches_a_plain_sort_on_random_changes():
    rng = random.Random(7529)
    base = dt.datetime(2026, 1, 1, 9)
    stamp = "{:%Y%m%dT%H%M%S}".format
    for _ in range(200):
        originals = [base + dt.timedelta(days=i) for i in range(40)]
        picks = sorted(rng.sample(range(40), 3))
        shifts = {p: rng.choice([None, *range(-200, 201, 37)]) for p in picks}
        events = [change(stamp(originals[p]),
                         None if h is None else stamp(originals[p] + dt.timedelta(hours=h)),
                         extra="\nSTATUS:CANCELLED" if h is None else "")
                  for p, h in shifts.items()]
        expected, hours = [], 0
        for i, value in enumerate(originals):
            hours = shifts.get(i, hours)
            if hours is not None:
                expected.append(value + dt.timedelta(hours=hours))
        text = cal(f"UID:a\nDTSTART:{stamp(base)}\nRRULE:FREQ=DAILY;COUNT=40", *events)
        assert list(only(text)) == sorted(expected), shifts


def test_rdate_periods_add_their_start():
    text = cal("UID:a\nDTSTART:20261221T090000Z\n"
               "RDATE;VALUE=PERIOD:20261222T100000Z/PT1H,20261223T110000Z/20261223T120000Z")
    assert days(only(text)) == ["12-21 09:00", "12-22 10:00", "12-23 11:00"]


def test_todo_and_journal_components():
    text = ("BEGIN:VCALENDAR\n"
            "BEGIN:VTODO\nUID:t\nDUE:20261231T170000\nEND:VTODO\n"
            "BEGIN:VTODO\nUID:n\nSUMMARY:someday\nEND:VTODO\n"
            "BEGIN:VJOURNAL\nUID:j\nDTSTART;VALUE=DATE:20261220\nEND:VJOURNAL\n"
            "END:VCALENDAR\n")
    due, undated, journal = [list(s) for s in read_calendar(text)]
    assert due == [dt.datetime(2026, 12, 31, 17)] and undated == []
    assert journal == [dt.date(2026, 12, 20)]
    with pytest.raises(ValidationError):
        read_calendar(text.replace("DUE:20261231T170000", "RRULE:FREQ=DAILY"))
