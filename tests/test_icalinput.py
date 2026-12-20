"""DTSTART + RRULE line input, and the ^^^ pointer under bad input."""
import datetime as dt
import io
from zoneinfo import ZoneInfo

import pytest

import recur
from recur import cli
from recur.errors import ParseError, pointer
from recur.zones import get_zone

RULE = "RRULE:FREQ=DAILY;COUNT=2"


@pytest.mark.parametrize("line, want", [
    ("DTSTART:20261218T090000", dt.datetime(2026, 12, 18, 9)),
    ("DTSTART:20261218T090000Z", dt.datetime(2026, 12, 18, 9, tzinfo=get_zone("UTC"))),
    ("DTSTART;TZID=Europe/Paris:20261218T090000",
     dt.datetime(2026, 12, 18, 9, tzinfo=ZoneInfo("Europe/Paris"))),
    ("DTSTART;VALUE=DATE:20261218", dt.date(2026, 12, 18)),
    ("dtstart;value=date-time:20261218t090000", dt.datetime(2026, 12, 18, 9)),
])
def test_dtstart_forms(line, want):
    rule, start = recur.parse_block(line + "\r\n" + RULE + "\n")
    assert rule == RULE
    assert start == want and type(start) is type(want)
    assert getattr(start, "tzinfo", None) == getattr(want, "tzinfo", None)


def test_rule_line_alone():
    assert recur.parse_block("FREQ=DAILY\n") == ("FREQ=DAILY", None)


@pytest.mark.parametrize("text", [
    "DTSTART:20261218T090000",                       # no rule
    RULE + "\n" + RULE,                              # two rules
    "DTSTART:20261218\n" + RULE,                     # date without VALUE=DATE
    "DTSTART;VALUE=DATE:20261218Z\n" + RULE,
    "DTSTART:20260230T090000\n" + RULE,              # 30 February
    "DTSTART:2026121\u0668T090000\n" + RULE,         # Arabic-Indic digit
    "DTSTART;TZID=Europe/Paris:20261218T090000Z\n" + RULE,
    "DTSTART;TZID=A;TZID=B:20261218T090000\n" + RULE,
    "DTSTART;FOO=1:20261218T090000\n" + RULE,
    "DTSTART 20261218T090000\n" + RULE,
    "DTSTART:20261218T090000\nDTSTART:20261218T090000\n" + RULE,
    "SUMMARY:x\n" + RULE,
    "x\n" + RULE,
    RULE + "\n" + "x" * 9000,
])
def test_bad_blocks_raise_only_recur_errors(text):
    with pytest.raises(recur.RecurError):
        recur.parse_block(text)


def test_bad_zone_in_block():
    with pytest.raises(recur.ZoneError):
        recur.parse_block("DTSTART;TZID=../../etc/passwd:20261218T090000\n" + RULE)


def _run(*args):
    out = io.StringIO()
    return cli.main(list(args), out), out.getvalue()


def test_cli_accepts_lines_and_stdin(monkeypatch):
    block = "DTSTART;TZID=Asia/Kolkata:20261218T090000\n" + RULE
    assert _run(block) == (0, "Fri 2026-12-18 09:00:00 +05:30\n"
                              "Sat 2026-12-19 09:00:00 +05:30\n")
    monkeypatch.setattr("sys.stdin", io.StringIO(block))
    assert _run("-")[1].startswith("Fri 2026-12-18")
    assert _run("why", block, "2026-12-19")[1].startswith("YES")


def test_cli_rejects_two_starts(capsys):
    code, _ = _run("DTSTART:20261218T090000\n" + RULE, "--start", "2026-01-01")
    assert code == 2 and "already has DTSTART" in capsys.readouterr().err


@pytest.mark.parametrize("text, under", [
    ("FREQ=DAILY;BYHOUR=25", "BYHOUR=25"),
    ("RRULE:FREQ=DAILY;BYHOUR=25", "BYHOUR=25"),
    ("FREQ=DAILY; COUNT=2", " "),
    ("DTSTART:20261318T090000\nFREQ=DAILY", "20261318T090000"),
    ("DTSTART:20261218T090000\nRRULE:FREQ=DAILY;FOO=1", "FOO=1"),
])
def test_cli_points_at_the_bad_part(capsys, text, under):
    assert _run(text)[0] == 2
    lines = capsys.readouterr().err.splitlines()
    source, marks = lines[-2], lines[-1]
    first = marks.index("^")
    assert source[first:first + marks.count("^")] == under


def test_pointer_is_ascii_and_cropped():
    out = pointer("A" * 500 + "\u00e9", 500)
    assert out.isascii() and max(len(x) for x in out.splitlines()) <= 74


EVENT = ("DTSTART;TZID=Europe/Paris:20261218T090000\n"
         "RRULE:FREQ=WEEKLY;COUNT=4\n"
         "EXDATE;TZID=Europe/Paris:20261225T090000\n"
         "RDATE;TZID=Europe/Paris:20261227T100000,20261228T100000")


def test_exdate_and_rdate_lines():
    event = recur.parse_event(EVENT)
    assert len(event.exdates) == 1 and len(event.rdates) == 2
    code, out = _run(EVENT)
    assert code == 0
    assert [line[4:14] for line in out.splitlines()] == [
        "2026-12-18", "2026-12-27", "2026-12-28", "2027-01-01", "2027-01-08"]


def test_why_knows_about_exdate_and_rdate():
    assert _run("why", EVENT, "2026-12-25")[1].startswith("NO")
    assert "EXDATE removes it" in _run("why", EVENT, "2026-12-25")[1]
    assert _run("why", EVENT, "2026-12-27")[1].startswith("YES")
    assert _run("why", EVENT, "2027-01-01")[1].startswith("YES")


def test_parse_block_never_drops_exdate():
    with pytest.raises(ParseError):
        recur.parse_block(EVENT)


def test_folded_lines_are_joined():
    folded = "DTSTART:20261218T090000\r\nRRULE:FREQ=DA\r\n ILY;COU\r\n\tNT=2\r\n"
    assert recur.parse_block(folded)[0] == "RRULE:FREQ=DAILY;COUNT=2"


@pytest.mark.parametrize("line", [
    "EXDATE:20261225", "EXDATE:20261225T090000,", "EXDATE;VALUE=PERIOD:20261225T090000",
    "RDATE:2026", "EXDATEX:20261225T090000", " starts with a space"])
def test_bad_date_lines(line):
    with pytest.raises(recur.RecurError):
        recur.parse_event(line + "\n" + RULE)


def test_exdate_of_another_kind_than_dtstart_is_refused():
    code, _ = _run("DTSTART:20261218T090000\n" + RULE + "\nEXDATE;VALUE=DATE:20261219")
    assert code == 2
