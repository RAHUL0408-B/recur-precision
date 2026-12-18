# Winter Championship plan (planning doc only, no project code before kickoff)

Kickoff: Fri 18 Dec 2026 18:00 UTC = 23:30 IST. Deadline: Mon 21 Dec 2026 18:00 UTC = 23:30 IST.
Target submission: Mon 21 Dec 12:00 UTC (11 hours of safety). Resubmit allowed, latest counts.

## Decision
- Lane: **Precision** (tests + hostile input). Fallback lane if it goes wrong: Endurance is NOT a fallback; instead keep scope small enough that Precision cannot fail.
- Project: **a strict RFC 5545 recurrence-rule (RRULE) engine** with exact time-zone/DST behaviour.
  - `parse(text)` -> rule object or a typed error. Never a raw crash.
  - `expand(rule, start, tz, limit/until)` -> lazy iterator of datetimes.
  - CLI: `python -m recur "FREQ=MONTHLY;BYDAY=-1FR" --start 2026-01-01T09:00 --tz Asia/Kolkata --count 5`
- Why this project: written spec (RFC 5545 s3.3.10), an independent oracle exists (python-dateutil `rrule`) for differential testing, and hostile inputs are natural (leap days, DST gaps, impossible rules, huge counts).

## Language
- **Python 3.11+**, implementation uses the standard library only (`zoneinfo`, `datetime`, `calendar`). Zero runtime dependencies.
- Tests: `pytest`. Oracle in tests only: `python-dateutil`. Both allowed in Precision.
- Why Python: judges can run it from a clean checkout in one command, no build step. `zoneinfo` gives real IANA zones. dateutil is the best available oracle. Rust/Go would be faster but add build friction and no good oracle.
- Verified on this machine: Python 3.14.4, pytest 9.2.0, python-dateutil 2.9.0, tzdata 2026.2 installed.
- Windows note: `zoneinfo` needs the `tzdata` package; list it in requirements and README.

## Scope (finish these, nothing else)
1. Parser: FREQ (DAILY, WEEKLY, MONTHLY, YEARLY), INTERVAL, COUNT, UNTIL, BYMONTH, BYMONTHDAY (incl. negative), BYDAY (incl. ordinals like -1FR, 2MO), BYSETPOS, BYYEARDAY, BYWEEKNO, WKST.
2. Expander implementing the RFC expand/limit table exactly.
3. Time zones: floating, UTC, IANA zones. DST gap (non-existent local time) and overlap (ambiguous time) have a documented policy, tested.
4. EXDATE, and simple RDATE.
5. Safety: max-iterations and max-year horizon so impossible rules (e.g. Feb 30) terminate; COUNT huge is lazy; input length cap.
6. CLI plus tiny library API.
7. Stage 2 (only after stages 1-6 are green and documented): HOURLY, MINUTELY, SECONDLY with BYHOUR/BYMINUTE/BYSECOND, so the engine covers the full RFC 5545 RRULE.
8. Extras that set us apart (see COMPETITORS.md N1-N8): `--explain`, `--why`, work budget, three-way verification, divergence report.
Not in scope (README will say so): BYEASTER and other extensions, RSCALE/non-Gregorian calendars, VTIMEZONE parsing, RECURRENCE-ID overrides.
See also RISKS.md and COMPETITORS.md.

## Proof of correctness (this is the score)
- Edge-case table in the README: each row = a case + the test that proves it.
- Differential fuzzing: seeded random valid rules, compare to dateutil, thousands per run. Any disagreement is investigated and classified as (a) my bug, (b) dateutil deviating from the RFC (documented, with the RFC quote).
- Hostile-input suite: empty string, only whitespace, 1MB string, duplicate keys, unknown keys, lowercase, wrong order, COUNT+UNTIL both, negative/zero/huge INTERVAL, BYMONTHDAY=0, BYDAY=0MO, 53-week years, year 1 and 9999, UNTIL before start, impossible rules, unicode, NUL bytes.
- Property tests: output is strictly increasing, all >= start, respects COUNT/UNTIL, idempotent parse/format round trip.
- One command: `pytest -q` (README line 1 of "Run").

## Timeline (IST, 72h from 23:30 Fri)
| Block | Hours | Goal |
|---|---|---|
| Fri night | 0-4 | Repo scaffold, parser, error types, first tests |
| Sat | 4-20 | Expander for all FREQs, BYDAY/BYSETPOS, tests passing, first differential run |
| Sat night/Sun | 20-40 | Time zones/DST, EXDATE, fuzz harness, fix disagreements |
| Sun | 40-56 | Hostile-input suite, safety limits, CLI, edge-case table |
| Mon | 56-68 | README final, fresh-clone test on clean venv, record video or live demo link |
| Mon | 68-72 | Submit by 12:00 UTC at the latest, then only resubmit for fixes |

## What makes it stand out for the overall $800 prize
- A small browser or terminal demo showing a rule and its next dates, plus a "why this date" explanation per result.
- README opens with the claim table and a one-line honest limitations list.
- Commit history with small, frequent commits.

## Submission checklist
- [ ] Registered at https://tally.so/r/5Xb5RQ (every member)
- [ ] Repo public, opens in a private window
- [ ] README: lane = Precision, run command, test command, decisions, AI usage, unhandled cases
- [ ] Fresh clone + one command passes
- [ ] No keys or tokens in repo
- [ ] Submission form (arrives at kickoff), roster with emails, one way to see it

## Scoring weights (landing page, read 2026-12-18)
Functionality 30, Discipline Mastery 30, Code Quality 20, Innovation 20. Brief itself lists the four criteria without weights. Consequence: Innovation is 20%, so `--explain`, `--why` and the divergence report matter; Code Quality is 20%, so keep modules small, typed, and documented.
Submission form: https://tally.so/r/YjOzrd (arrives by email and Discord at kickoff).

## Rules reminders
- No project code before 18:00 UTC Fri. This file and the empty repo are planning only.
- Anyone on the team can explain all code (AI use allowed, must be disclosed in README).
- Do not commit from the home-folder git repo. This folder gets its own `git init`.
