# Three-way comparison: recur, rrule.js 2.8.1, python-dateutil 2.9

Random rules (floating local time, first 40 occurrences), seed 2026. 3,494 rules
that recur accepts were generated; 1,500 of them (six parts of 250) were run
through rrule.js. 70 did not finish in rrule.js within 0.3 s and are not counted.

| Outcome over the 1,430 finished rules | Rules |
|---|---|
| All three give the same dates | 1,195 |
| Only rrule.js differs (recur and dateutil agree) | 166 |
| recur differs from dateutil, each one a documented case D1-D5 ([DIVERGENCES.md](DIVERGENCES.md)) | 69 |
| Unexplained difference for recur | **0** |

Of the 166 rrule.js-only cases, 96 are output that is not in time order (often a
BYHOUR list written as `12,10`). Others include the same date emitted twice with
repeated BYSETPOS matches, and different times of day. We did not report or
analyse each of them further: two independent implementations agree there.

rrule.js is a port of python-dateutil, so it is not a fully independent opinion
on the D1-D5 cases.

## Run it yourself

    pip install -r requirements.txt
    npm install rrule@2.8.1 --ignore-scripts          # in a separate empty folder
    PYTHONPATH=. python tools/compare_rrulejs/gen.py 2026 1500 cases.json
    node tools/compare_rrulejs/cmp.js /path/to/node_modules/rrule cases.json diffs.json

The first command after install writes the cases; the second prints the tally and
writes every difference to `diffs.json`. rrule.js is not a dependency of recur.

## Scores on the RFC's own examples

The 31 examples in `recur/_vectors.py`, run once through each engine:

| Engine | Matching |
|---|---|
| recur (current) | 31 of 31 |
| recur, first build-night version (commit 1f199e2) | 31 of 31 |
| brute-force reference | 31 of 31 |
| python-dateutil 2.9 | 31 of 31 |
| rrule.js 2.8.1 | 31 of 31 |

All engines pass, so these examples cannot rank them.

## First version against the current one

1,500 random rules, seed 2026. 1,125 were DAILY to YEARLY: 1,124 gave identical
dates, and 1 is now refused because it can never match (the old version returned
dates for it). The other 375 were HOURLY, MINUTELY or SECONDLY, which the first
version did not support (it raised KeyError).

## Rules that should be refused

14 rules that RFC 5545 forbids, or that can never produce a date, started at
2026-01-01 09:00. The list was chosen by us to probe strictness, so it is not a
random sample; the other libraries are lenient by design.

| Library | Refused |
|---|---|
| recur | 14 of 14 (`tests/test_extremes.py`) |
| python-dateutil 2.9 | 4 of 14 |
| rrule.js 2.8.1 | 3 of 14 |

    FREQ=DAILY;COUNT=3;UNTIL=20270101T000000
    FREQ=MONTHLY;BYWEEKNO=20
    FREQ=DAILY;BYYEARDAY=100
    FREQ=WEEKLY;BYMONTHDAY=1
    FREQ=WEEKLY;BYDAY=1MO
    FREQ=DAILY;BYSETPOS=1
    FREQ=DAILY;BYHOUR=25
    FREQ=YEARLY;BYMONTH=13
    FREQ=MONTHLY;BYDAY=0MO
    FREQ=DAILY;FOO=1
    FREQ=DAILY;FREQ=WEEKLY
    FREQ=DAILY;INTERVAL=0
    FREQ=MONTHLY;BYDAY=MO;BYSETPOS=0
    FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=30
