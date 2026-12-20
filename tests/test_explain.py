import datetime as dt
import pytest
import recur
from recur import explain, why

S = dt.datetime(2026, 1, 30, 9, 0)


@pytest.mark.parametrize("rule,words", [
    ("FREQ=DAILY", ["Every day"]),
    ("FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,WE", ["Every 2 weeks", "Monday and Wednesday"]),
    ("FREQ=MONTHLY;BYDAY=-1FR", ["last Friday"]),
    ("FREQ=MONTHLY;BYDAY=2MO,-2TU", ["2nd Monday", "2nd to last Tuesday"]),
    ("FREQ=YEARLY;BYMONTH=1,12;BYMONTHDAY=1", ["January and December"]),
    ("FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1", ["keeping only the last match"]),
    ("FREQ=DAILY;COUNT=1", ["for 1 occurrence."]),
    ("FREQ=DAILY;COUNT=5", ["for 5 occurrences."]),
    ("FREQ=DAILY;UNTIL=20261224", ["until 24 December 2026"]),
    ("FREQ=HOURLY;BYHOUR=9,17", ["in hour 9 and 17"]),
])
def test_explain(rule, words):
    text = explain(rule)
    for w in words:
        assert w in text, text


def test_why_yes_and_no_with_reasons():
    rule = "FREQ=MONTHLY;BYDAY=-1FR"
    yes = why(rule, S, dt.date(2026, 1, 30))
    assert yes.occurs and "produced by the rule" in str(yes)
    no = why(rule, S, dt.date(2026, 2, 6))
    assert not no.occurs and "BYDAY" in str(no) and "1st" in str(no)


def test_why_interval_and_month_and_before_start():
    assert "INTERVAL=2" in str(why("FREQ=WEEKLY;INTERVAL=2;BYDAY=FR", S, dt.date(2026, 2, 6)))
    assert "BYMONTH" in str(why("FREQ=YEARLY;BYMONTH=3;BYMONTHDAY=30", S, dt.date(2027, 1, 30)))
    assert "before DTSTART" in str(why("FREQ=DAILY", S, dt.date(2026, 1, 1)))


def test_why_count_until_setpos():
    assert "COUNT=2" in str(why("FREQ=DAILY;COUNT=2", S, dt.date(2026, 2, 20)))
    assert "UNTIL" in str(why("FREQ=DAILY;UNTIL=20260205T000000", S, dt.date(2026, 2, 20)))
    r = why("FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1", S, dt.date(2026, 2, 26))
    assert not r.occurs and "BYSETPOS" in str(r)
    assert why("FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1", S, dt.date(2026, 2, 27)).occurs


def test_why_never_leaks_other_errors():
    for rule in ["FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=30", "FREQ=DAILY;COUNT=3;UNTIL=20270101"]:
        try:
            why(rule, S, dt.date(2026, 3, 1))
        except recur.RecurError:
            pass


def test_why_byday_reads_as_a_sentence():
    text = str(why("FREQ=MONTHLY;BYDAY=-1FR", dt.datetime(2026, 1, 1, 9), dt.date(2026, 2, 20)))
    assert ("this is the 3rd Friday of the month (the 2nd to last one), "
            "which BYDAY does not allow") in text
