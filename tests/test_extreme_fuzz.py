"""Random rules started at the very ends of the calendar, in far-east and
far-west zones: nothing but RecurError may escape."""
import datetime as dt
import random
from itertools import islice
from zoneinfo import ZoneInfo

import recur
from recur._fuzz import random_rule, random_subdaily_rule

ZONES = [None, "UTC", "Pacific/Kiritimati", "Pacific/Pago_Pago", "Asia/Kolkata",
         "America/New_York"]
STARTS = [dt.datetime(1, 1, 1), dt.datetime(1, 1, 2, 23, 30),
          dt.datetime(9999, 12, 25, 12), dt.datetime(9999, 12, 31, 23, 30),
          dt.datetime(2026, 1, 1, 9)]
UNTILS = ["", ";UNTIL=99991231T235959", ";UNTIL=00010102T000000"]


def test_only_recur_errors_at_the_ends_of_time():
    rng = random.Random(11)
    for i in range(1500):
        text = (random_subdaily_rule if i % 3 == 0 else random_rule)(rng)
        until = rng.choice(UNTILS)
        if until:
            text = ";".join(p for p in text.split(";") if not p.startswith("COUNT")) + until
        start = rng.choice(STARTS)
        zone = rng.choice(ZONES)
        if zone:
            start = start.replace(tzinfo=ZoneInfo(zone))
            text = text.replace("235959", "235959Z").replace("T000000", "T000000Z")
        try:
            got = list(islice(recur.expand(text, start, budget=recur.Budget(3000)), 5))
            if got:
                recur.why(text, start, got[-1], budget_days=3000)
        except recur.RecurError:
            pass
        except Exception as error:  # report the rule that broke
            raise AssertionError(f"{text} @ {start}: {error!r}") from error
