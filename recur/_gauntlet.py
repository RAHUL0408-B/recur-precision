"""A fixed list of hostile inputs. Used by the tests and by
`python -m recur gauntlet`. Each entry is (label, rule_text, dtstart)."""
import datetime as dt
import time
from itertools import islice

from . import Budget, RecurError, expand

T = dt.datetime(2026, 1, 1, 9, 0)

CASES = [
    ("empty string", "", T),
    ("only a semicolon", ";", T),
    ("missing FREQ", "INTERVAL=2", T),
    ("duplicate FREQ", "FREQ=DAILY;FREQ=WEEKLY", T),
    ("unknown part", "FREQ=DAILY;FOO=1", T),
    ("COUNT and UNTIL together", "FREQ=DAILY;COUNT=3;UNTIL=20270101T000000", T),
    ("Arabic-Indic digit in COUNT", "FREQ=DAILY;COUNT=\u0663", T),
    ("NUL byte", "FREQ=DAILY\x00", T),
    ("BYMONTHDAY=0", "FREQ=MONTHLY;BYMONTHDAY=0", T),
    ("BYDAY=0MO", "FREQ=MONTHLY;BYDAY=0MO", T),
    ("ordinal BYDAY with WEEKLY", "FREQ=WEEKLY;BYDAY=1MO", T),
    ("BYSETPOS without another BY part", "FREQ=DAILY;BYSETPOS=1", T),
    ("30 February (never matches)", "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=30", T),
    ("31 April, June, Sep, Nov", "FREQ=YEARLY;BYMONTH=4,6,9,11;BYMONTHDAY=31", T),
    ("week 53 only in June (never matches)", "FREQ=YEARLY;BYWEEKNO=53;BYDAY=MO;BYMONTH=6", T),
    ("1 MB of BYHOUR values", "FREQ=DAILY;BYHOUR=" + ",".join(["1"] * 600_000), T),
    ("700 repeated BYHOUR values", "FREQ=DAILY;BYHOUR=" + ",".join(["1"] * 700) + ";COUNT=3", T),
    ("COUNT = 999999999 (lazy)", "FREQ=DAILY;COUNT=999999999", T),
    ("INTERVAL = 999999999", "FREQ=DAILY;INTERVAL=999999999;COUNT=5", T),
    ("path traversal in text", "../../etc/passwd", T),
    ("right-to-left override", "FREQ=DAILY\u202e", T),
    ("start in year 9999", "FREQ=DAILY", dt.datetime(9999, 12, 30)),
    ("start in year 1", "FREQ=MONTHLY;COUNT=3", dt.datetime(1, 1, 31)),
    ("UNTIL before start", "FREQ=DAILY;UNTIL=20200101T000000", T),
    ("Feb 29 every 3 years", "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=29;INTERVAL=3;COUNT=2", T),
    ("not a string (None)", None, T),
    ("start is a string", "FREQ=DAILY", "2026-01-01"),
]


def run_case(rule, start, limit=5):
    """Return (outcome, seconds). outcome is 'ok: ...' or 'rejected: ...'.
    Raises if anything other than RecurError escapes."""
    t0 = time.perf_counter()
    try:
        got = list(islice(expand(rule, start, budget=Budget(100_000)), limit))
        outcome = f"ok: {len(got)} result(s)"
    except RecurError as e:
        outcome = f"rejected: {str(e)[:90]}"
    return outcome, time.perf_counter() - t0
