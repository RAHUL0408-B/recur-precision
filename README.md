# RightDay (engine: recur), a strict RFC 5545 recurrence-rule engine

**Discipline: Precision.** Code Olympics Winter 2026. Solo entry.

**Live demo (runs the real engine in your browser, nothing to install): https://rahul0408-b.github.io/recur-precision/docs/demo.html**

recur turns a recurrence rule such as `FREQ=MONTHLY;BYDAY=-1FR` ("the last
Friday of every month") plus a start time and a time zone into exact dates. It
implements the complete RRULE of RFC 5545 (all seven frequencies and every BY
part) with exact daylight-saving behaviour, uses **no runtime dependencies**,
and proves itself: `python -m recur selfcheck` re-verifies the engine live.

## Run it

```
pip install -r requirements.txt     # tzdata (zone database on Windows), pytest, python-dateutil (tests only)
pytest -q                           # the ONE command that runs the whole test suite
python -m recur selfcheck           # live proof: RFC examples, independent reference, hostile input
```

Python 3.9 or newer. The engine itself imports only the standard library
(`zoneinfo` needs the `tzdata` package on Windows).

Last full local run: `440 passed, 27 deselected in 44.2s` (the 27 are long fuzz runs marked `slow`; run them with `pytest -m slow`)

### Use it

```
$ python -m recur next "FREQ=MONTHLY;BYDAY=-1FR" --start 2026-01-01T09:00 --tz Asia/Kolkata --limit 4 --explain
Every month on the last Friday.
Fri 2026-01-30 09:00:00 +05:30
Fri 2026-02-27 09:00:00 +05:30
Fri 2026-03-27 09:00:00 +05:30
Fri 2026-04-24 09:00:00 +05:30

$ python -m recur why "FREQ=MONTHLY;BYDAY=-1FR" 2026-02-20 --start 2026-01-01T09:00
NO
  this is the 3rd Friday of the month (the 2nd to last one), which BYDAY does not allow

$ python -m recur why "FREQ=MONTHLY;BYDAY=-1FR" 2026-02-27 --start 2026-01-01T09:00
YES
  INTERVAL=1: this month is selected
  Friday 2026-02-27 passes every date filter of the rule
  it is produced by the rule

$ python -m recur next "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=30"
error: this rule can never match: no month in BYMONTH has a day 30 (for example 30 February)
(exit code 2)

$ python -m recur next "FREQ=DAILY;BYHOUR=25"
error: BYHOUR=25 is out of range (at position 11). Hint: allowed values: 0..23
(exit code 2)
```

Library:

```python
import datetime as dt, recur
from zoneinfo import ZoneInfo
start = dt.datetime(2026, 1, 1, 9, 0, tzinfo=ZoneInfo("America/New_York"))
for when in recur.expand("FREQ=WEEKLY;BYDAY=MO,WE;COUNT=3", start):
    print(when)
print(recur.explain("FREQ=WEEKLY;INTERVAL=2;BYDAY=MO"))      # plain English
print(recur.why("FREQ=MONTHLY;BYDAY=-1FR", start, dt.date(2026, 2, 20)))
rs = recur.RuleSet(start, "FREQ=DAILY;COUNT=5", exdates=[start])  # RDATE / EXDATE
```

### Paste iCalendar lines, see where input is wrong

```
python -m recur 'DTSTART;TZID=Europe/Paris:20261218T090000
RRULE:FREQ=MONTHLY;BYDAY=-1FR;COUNT=3'
```

Add `EXDATE` and `RDATE` lines to skip or add dates. The same text can come from
standard input (`python -m recur -`). Folded long lines are joined. Other
properties are rejected rather than ignored.
A malformed rule or line is shown with `^^^` under the bad part (rules that are
valid line by line but forbidden together get a message without a mark).
Tests: `tests/test_icalinput.py`.

### Read a whole calendar file

```
python -m recur ics my-calendar.ics --limit 5
```

It lists the dates of every event, with cancelled dates left out and moved ones
(`RECURRENCE-ID`) shown at their new time. Time zones defined inside the file
(`VTIMEZONE`, for names such as Outlook's "Eastern Standard Time") work. In
Python: `recur.read_calendar(text)` or `recur.upcoming(text)`. The demo page has
the same thing under "Input format: Whole .ics calendar file".
Tests: `tests/test_ics.py`.

### Other calendars (RFC 7529 `RSCALE`)

```
python -m recur 'RSCALE=HEBREW;FREQ=YEARLY;BYMONTH=5L;BYMONTHDAY=8;SKIP=FORWARD' --start 2014-02-08
```

Yearly and monthly rules in the Gregorian, Hebrew, Ethiopic, Coptic and Islamic
civil calendars, with `SKIP` for dates that do not exist in some years. `why` does
not handle these. Tests: `tests/test_rscale.py`.

## What makes it different

1. **It proves itself on demand.** `python -m recur selfcheck` replays the RFC's
   worked examples, races the engine against a brute-force reference written
   separately (`recur/_reference.py`, no shared code) on random rules, runs a
   hostile-input gauntlet, cross-checks python-dateutil, and tests six "laws" that need no expected answer
   (for example: moving DTSTART 400 years later must give the same series, because
   the Gregorian calendar repeats every 146,097 days = a whole number of weeks):

```
recur selfcheck (seed 2026): proving the engine live
 PASS  RFC 5545 worked examples                       31/31
 PASS  engine vs independent reference, DAILY..YEARLY 132 random rules, 0 differences (18 skipped)
 PASS  engine vs independent reference, HOURLY..SECONDLY 117 random rules, 0 differences (33 skipped)
 PASS  hostile-input gauntlet                         27/27 ended cleanly, slowest 0.21s
 PASS  third opinion: python-dateutil                 115 agree, 0 unexplained, 21 in known divergences
 PASS  metamorphic laws (400-year shift, UNTIL...)    68 random rules x 6 laws, 0 violations (7 skipped)
ALL CHECKS PASSED
```

2. **It explains.** `explain` says what a rule means; `why` names the exact rule
   part that accepts or rejects a given date. We did not find another recurrence engine that does this.
3. **Every date is computed from the start time's wall clock, never from the
   previous date**, so a daylight-saving change cannot make times drift. A
   daily 02:30 series across the New York spring-forward night:

```
Fri 2007-03-09 02:30 -0500
Sat 2007-03-10 02:30 -0500
Sun 2007-03-11 03:30 -0400
Mon 2007-03-12 02:30 -0400
```

   (the 11th does not have a 02:30, so it becomes 03:30 as RFC 5545 section
   3.3.5 requires; the 12th is 02:30 again.)
4. **The work is bounded, not just the output.** A rule that can never match
   fails fast with a clear message or stops at a work budget; it never freezes.
5. **Nothing is silently ignored.** Unknown, duplicate, out-of-range or
   conflicting parts are errors that name the token and position.
6. **dateutil is a third opinion, not the oracle.** We found where it departs
   from the RFC wording and documented each case: [docs/DIVERGENCES.md](docs/DIVERGENCES.md).

Also compared with the JavaScript library rrule.js: no unexplained difference in 1,430 random rules. See [docs/COMPARISON.md](docs/COMPARISON.md).

### Strictness compared with two common libraries

On 14 forbidden or impossible rules (a list we chose, not a random sample),
recur refused 14, python-dateutil 4 and rrule.js 3. Details and the list:
[docs/COMPARISON.md](docs/COMPARISON.md).

## Edge cases covered (each claim points at its test)

| Claim | Test |
|---|---|
| All RFC 5545 section 3.8.5.3 examples with a printed date list (31 vectors incl. WKST=MO vs SU, BYSETPOS, EXDATE example 28) | `tests/test_rfc_examples.py`, `tests/test_ruleset.py` |
| RFC erratum 3883 (example 33 has a wrong UNTIL) shown both ways | `tests/test_subdaily.py::test_rfc_ex33_*` |
| Parser rejects empty, duplicate, unknown, out-of-range, signed/zero, malformed, non-ASCII digit, NUL, spaces, 5 KB input | `tests/test_parser.py` |
| Every RFC-forbidden combination of parts is rejected | `tests/test_hostile.py::test_forbidden_combinations_each_rejected` |
| Random garbage and mutated rules (7,000 inputs) never raise anything but `RecurError` | `tests/test_hostile.py::test_random_garbage_*`, `test_mutated_*` |
| 30 February and other never-matching rules fail instantly | `tests/test_hostile.py::test_impossible_rules_*` |
| Subtle never-matching rules stop at the work budget | `tests/test_hostile.py::test_subtly_unsatisfiable_*` |
| Huge COUNT / INTERVAL, 1 MB rule, 700 repeated BYHOUR values | `tests/test_hostile.py` |
| Leap years 1900/2000/2100, Feb 29 yearly, 53-week years | `tests/test_calendar_math.py`, `tests/test_hostile.py` |
| Week numbers equal Python's `isocalendar()` on every day 1900-2100 | `tests/test_calendar_math.py` |
| DST gap, DST overlap, 30-minute DST (Lord Howe), no-DST zone, Samoa skipping a whole day | `tests/test_zones_dst.py` |
| Hourly/minutely series across both DST changes step in real time | `tests/test_subdaily.py` |
| UNTIL must match DTSTART's kind; inclusive; UTC instants compared across zones | `tests/test_zones_dst.py`, `tests/test_ruleset.py` |
| Years 1 and 9999 | `tests/test_hostile.py`, `tests/test_zones_dst.py` |
| Zone names: unknown, path traversal, NUL, empty, 200 characters | `tests/test_zones_dst.py::test_bad_zone_names` |
| Engine = independent reference on random rules (DAILY..YEARLY and HOURLY..SECONDLY) | `tests/test_differential.py` (long runs: `pytest -m slow`) |
| RDATE, EXDATE, duplicates count once, EXDATE beats RDATE | `tests/test_ruleset.py` |
| `explain` and `why` | `tests/test_explain.py` |
| CLI output and exit codes (0 ok, 2 bad rule, 3 work budget) | `tests/test_cli.py` |
| 27-case hostile gauntlet ends cleanly in under 2 s each | `tests/test_gauntlet.py`, `python -m recur gauntlet` |
| Invariants in 12 awkward zones (Dublin's negative DST, Casablanca, Chatham +12:45, Samoa, Lord Howe...): strictly increasing instants, COUNT and UNTIL respected, no wall-clock drift, text round-trips | `tests/test_properties.py` |
| Every one of the ~600 IANA zones: a daily series over 400 days never repeats an instant and never drifts off its wall time except inside a real gap (the 800-day, two-times version is `slow`) | `tests/test_zones_dst.py::test_every_iana_zone_daily_never_drifts_or_repeats` |
| Rules that can never match (30 February, BYSETPOS beyond the period size) are rejected up front | `tests/test_hostile.py::test_unreachable_setpos_is_rejected_at_once` |
| Metamorphic laws on random rules: COUNT=k is a prefix of the open series; UNTIL = k-th result gives exactly k; DTSTART +400 years gives the same series; UTC equals floating wall times; `to_text()` round-trips; `why` agrees with the engine on every day. A test proves the checker fails when a law is broken | `tests/test_metamorphic.py` |
| Whole `.ics` files: RRULE, RDATE (also periods), EXDATE, moved, cancelled, stand-alone and this-and-future RECURRENCE-ID, to-dos, journal entries, all-day events, folded lines, alarms skipped, file size and count limits, 1,500 damaged files raise only `RecurError` | `tests/test_ics.py` |
| A VTIMEZONE for US Eastern under a non-IANA name gives the same times and offsets as the IANA database, including both clock changes and every quarter hour around them | `tests/test_ics.py::test_custom_zone_*` |
| Hebrew, Ethiopic, Coptic and Islamic civil month starts and lengths equal ICU's (from Node.js) for every month 1900-2200 | `tests/test_rscale.py::test_every_month_1900_to_2200_matches_icu` |
| RFC 7529 examples (Ethiopic 13th month, Hebrew leap month, Gregorian leap day); SKIP both ways; RSCALE=GREGORIAN equals the main engine on 300 random rules | `tests/test_rscale.py` |
| No secret patterns, key files or large files in the repository | `tests/test_repo_hygiene.py` |
| CLI: `--limit` capped, error text always ASCII, closed pipe (`| head`) is quiet on Linux and Windows, exit codes | `tests/test_cli.py` |

## What it does NOT handle (on purpose, stated so nothing is claimed without proof)

* `RSCALE` is limited to the five arithmetic calendars above, `FREQ=YEARLY` or
  `MONTHLY`, and `BYMONTH` / `BYMONTHDAY`. Chinese and other astronomical
  calendars are refused, and so is Islamic by moon sighting.
* From `.ics` files it reads events, to-dos, journal entries and their time
  zones, start dates only (no durations or end times). It refuses EXRULE, more
  than one RRULE, and a "this and all future" move of more than a year. A
  VTIMEZONE rule must be yearly and is followed up to the year 2200. RDATE
  periods work in whole files, not in pasted lines.
* Strict where the RFC says "ignore": BYHOUR/BYMINUTE/BYSECOND with a DATE start
  and COUNT together with UNTIL are errors, not silently dropped.
* Choices the RFC leaves open are listed in [docs/DECISIONS.md](docs/DECISIONS.md);
  where dateutil disagrees see [docs/DIVERGENCES.md](docs/DIVERGENCES.md).
* In time zones the brute-force reference is compared for DAILY to YEARLY only;
  daylight saving for HOURLY, MINUTELY and SECONDLY is pinned by explicit tests.
* Zone data comes from the installed tz database (`tzdata`); results for far-future
  dates follow its current rules.
* Search work is bounded (400,000 candidate days without a result by default); a rule that
  needs more raises `BudgetExceededError`, which can be raised through `Budget`.
* Leap second `BYSECOND=60` is treated as 59.

## Main decisions

See [docs/DECISIONS.md](docs/DECISIONS.md): 29 numbered decisions, each with the RFC
section or erratum behind it and the test that pins it. Design in one paragraph:
a hand-written tokenizer (no regular expressions, so no backtracking attacks) feeds a
validator that applies the RFC's rules table; the engine builds each period's candidate
days with the RFC's expand/limit table, applies BYSETPOS, resolves wall-clock times in the
zone last, and reports everything through one exception family (`RecurError`).

## Layout

```
recur/            parser, validator, engine, subdaily engine, zones, ruleset, explain, cli
recur/_reference.py   independent brute-force oracle (also run by selfcheck)
recur/_vectors.py     the RFC examples as data
recur/_metamorphic.py laws that must hold for any correct engine (prefix, UNTIL, 400-year shift, UTC, round trip, why)
recur/_gauntlet.py    the hostile inputs
recur/rscale.py       repeat rules in other calendars (RFC 7529)
recur/ics.py          whole .ics files; recur/vtimezone.py time zones defined in them
tests/            pytest suite
docs/             DECISIONS.md, DIVERGENCES.md
planning/         pre-kickoff research and plan (contains no project code)
```

## How AI tools were used

This project was built with **Claude Code (Claude Sonnet 5.5)** working in the
repository at the participant's direction. The participant chose the lane and the
project, approved the plan, and is the entrant; Claude researched prior art and
the RFC before kickoff (the notes in `planning/`, no project code), then wrote the
code, the tests and this README during the 72-hour window, running the tests and the
differential checks as it went. Bugs the tests found along the way (a year-9999
OverflowError in the week maths, a wrong-type leak from `expand`, a fold comparison
bug in DST overlaps) were fixed and kept as regression tests. The commit history shows
the build.

## License

MIT. See [LICENSE](LICENSE).
