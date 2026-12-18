# Where python-dateutil differs from RFC 5545 (and from recur)

recur is checked against three independent sources: the RFC's own worked
examples, a brute-force reference written for this project
(`recur/_reference.py`, shares no code with the engine), and python-dateutil.
dateutil is a useful third opinion but it is not the specification. In random
testing it agrees with recur on almost every rule. The differences below are the
exceptions; each one is reproducible with the command shown.

`python -m recur selfcheck` classifies every dateutil difference into one of
these ids and reports anything it cannot explain as a failure.

Run any example: `python -c "import recur,datetime as d; print(list(recur.expand('RULE', START)))"`.

| id | Rule (start) | recur | dateutil | Why recur follows this |
|---|---|---|---|---|
| D1 | `FREQ=YEARLY;BYDAY=1SA,TH;COUNT=3` (1997-09-08 14:30) | Thu 11, 18, 25 Sep | nothing | RFC 5545 3.3.10: BYDAY is a list, any entry may match. dateutil requires a day to match both the plain and the numbered entries. |
| D2 | `FREQ=YEARLY;BYWEEKNO=20;COUNT=3` (Thu 2024-05-16) | 16 May 2024, 15 May 2025, 14 May 2026 (one per week) | 16, 17, 18 May ... (every day of week 20) | RFC: values not given by the rule come from DTSTART, so the weekday is DTSTART's. |
| D3 | `FREQ=YEARLY;BYWEEKNO=-2;COUNT=1` (Thu 1998-05-14) | Thu 1998-12-24 | Mon 1998-12-21 | Same as D2 for the weekday. Week -2 is counted from the end of the week-year that contains the day (1998 has 53 ISO weeks, so -2 is week 52). |
| D4 | `FREQ=YEARLY;BYMONTH=1;BYWEEKNO=52;BYDAY=SU;COUNT=4` (2019-08-27) | starts 2022-01-02 | starts 2023-01-01 | 2022-01-02 is a Sunday in ISO week 52 of 2021 (`date(2022,1,2).isocalendar()` = (2021, 52, 7)). The days of January that belong to the previous week-year are real week-52 days. |
| D5 | `FREQ=WEEKLY;BYDAY=WE,SU;BYSETPOS=1;COUNT=3` (Sun 2013-08-04) | Wed 7, 14, 21 Aug | Sun 4 Aug, Wed 7, Wed 14 | recur applies BYSETPOS to the whole week and only then drops days before DTSTART, like it does for DAILY, MONTHLY and YEARLY. dateutil treats only the first WEEKLY period as truncated, which is inconsistent with its own MONTHLY and YEARLY behaviour. See DECISIONS.md #6. |

## Not a divergence: things dateutil and recur agree on
Everything the RFC lists in section 3.8.5.3 is checked against the RFC's printed
dates, not against dateutil (`tests/test_rfc_examples.py`).

## One RFC example is wrong as printed
Example 33 prints `UNTIL=19970902T170000Z`. That is 13:00 in New York, which
cuts off the 15:00 occurrence the RFC itself lists. Erratum 3883 corrects it to
`210000Z`. `tests/test_subdaily.py` shows both: the corrected value gives the
RFC's three times, the printed value gives two.

## Other engines' reported bugs, and what recur does
These come from public issue trackers (links in `planning/COMPETITORS.md`) and
were not run by us against those libraries; they are the reasons for recur's design:

* Impossible rules freezing a process (only output was bounded, not work): recur
  rejects the obvious ones at validation time and bounds the work for the rest.
* DST drift (each date computed from the previous): recur computes every date
  from DTSTART's wall clock.
* BYSETPOS honoured only for some frequencies: recur supports it for all seven.
* Silently dropped input: recur raises an error naming the token and position.
