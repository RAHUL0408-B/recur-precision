# Design plan: files, functions, tests, build order (paper plan only, no code)

Package name: `recur`. Python 3.9+, stdlib only at runtime. Names below are proposals; adjust while building.

## File layout
| Path | Purpose |
|---|---|
| `README.md` | Lane, run/test commands, claim table (case -> test), decisions, limitations, AI use |
| `requirements.txt` | `tzdata` (runtime on Windows), `pytest`, `python-dateutil` (tests only) |
| `pyproject.toml` | Metadata, pytest config, markers (`slow`) |
| `.github/workflows/ci.yml` | Run tests on Linux and Windows, Python 3.9/3.11/3.13 |
| `.gitignore` | caches, venv, no secrets |
| `recur/__init__.py` | Public API: `parse`, `expand`, `explain`, errors |
| `recur/errors.py` | Error classes |
| `recur/model.py` | Immutable rule data class and enums |
| `recur/tokenizer.py` | Hand-written splitter, no regex backtracking |
| `recur/parser.py` | Text to validated rule |
| `recur/validate.py` | Cross-part rules (the RFC tables) |
| `recur/calendar_math.py` | Leap years, month lengths, ISO weeks, weekday offsets, year-day maths |
| `recur/zones.py` | Zone lookup, DST gap/overlap resolution |
| `recur/engine.py` | Period iteration and BY-part expand/limit |
| `recur/budget.py` | Work budget (periods scanned, candidates) |
| `recur/ruleset.py` | DTSTART + RRULE + EXDATE + RDATE combination |
| `recur/explain.py` | Plain-English description and per-date reason |
| `recur/cli.py`, `recur/__main__.py` | Command line |
| `tests/test_parser.py` | Valid and invalid syntax |
| `tests/test_validate.py` | Forbidden combinations (one test per RFC prohibition) |
| `tests/test_rfc_examples.py` | All 38 RFC 3.8.5.3 examples with RFC dates |
| `tests/test_calendar_math.py` | Leap/century, 53-week years, negative indices |
| `tests/test_zones_dst.py` | Gap, overlap, odd zones |
| `tests/test_bysetpos.py` | BYSETPOS for every frequency |
| `tests/test_hostile.py` | Hostile-input suite |
| `tests/test_budget.py` | Impossible rules finish in time, clean error |
| `tests/test_properties.py` | Invariants (ordering, bounds, round trip) |
| `tests/test_differential.py` | Compare to reference oracle and dateutil, seeded |
| `tests/reference.py` | My own slow brute-force reference engine (test-only) |
| `tests/test_cli.py` | CLI output and exit codes |
| `docs/DIVERGENCES.md` | Cases where dateutil differs from the RFC, with RFC quote |
| `docs/DECISIONS.md` | Each ambiguous RFC point and the choice made |

## Errors (errors.py)
- `RecurError` base (everything we raise derives from it).
- `ParseError` (position, token, hint) -> subclasses: `UnknownPartError`, `DuplicatePartError`, `ValueRangeError`, `SyntaxProblemError`.
- `ValidationError` (forbidden combination, e.g. BYWEEKNO with MONTHLY).
- `ZoneError` (unknown zone name, tzdata missing).
- `BudgetExceededError` (work limit hit).
- `ExpansionLimitError` (year 9999 reached).

## Data model (model.py)
- `Freq` enum, `Weekday` enum.
- `WeekdayNum` (weekday, ordinal or none).
- `Rule`: freq, interval, count, until, by_second/minute/hour, by_day, by_monthday, by_yearday, by_weekno, by_month, by_setpos, wkst. Frozen, hashable, with `to_text()` for round trips.

## Functions (by module)
- tokenizer: `split_parts(text)` -> list of (name, value, position); enforces length cap, ASCII-only, no NUL.
- parser: `parse(text)` -> Rule; helpers `parse_int_list(value, lo, hi, signed)`, `parse_weekday_list`, `parse_until(value)`, `parse_weekday`.
- validate: `validate(rule, dtstart_kind)`; one function per RFC prohibition (`check_count_until`, `check_byday_ordinal`, `check_byweekno`, `check_byyearday`, `check_bymonthday`, `check_bysetpos_needs_other`, `check_until_type`).
- calendar_math: `is_leap`, `days_in_month`, `weekday_of`, `nth_weekday_of_month`, `nth_weekday_of_year`, `iso_week_start`, `weeks_in_year(year, wkst)`, `resolve_negative(index, size)`, `year_day_to_date`.
- zones: `get_zone(name)`, `resolve_local(naive, zone)` (gap -> pre-gap offset, overlap -> first), `to_utc(aware)`.
- budget: `Budget(max_periods, max_candidates, max_year)` with `spend_period()`, `spend_candidates(n)`.
- engine: `expand(rule, dtstart, tz=None, budget=None)` -> lazy iterator; internals `period_starts`, `candidates_for_period` (apply BY parts in the RFC order), `apply_setpos`, `dedupe_sorted`, `anchor_to_dtstart` (wall-clock from DTSTART every time).
- ruleset: `RuleSet(dtstart, rrule, exdates, rdates)` with `.between(a, b)`, `.first(n)`, `.contains(dt)`.
- explain: `explain(rule)` -> sentence; `why(rule, dt)` -> which parts selected it.
- cli: `main(argv)`; options `--start`, `--tz`, `--count`, `--until`, `--limit`, `--explain`, `--why`, `--json`, `--seed` (for self-check); exit codes: 0 ok, 2 invalid rule, 3 budget exceeded.

## Test plan by area
1. Parser: valid forms, case policy, whitespace policy, unknown/duplicate keys, empty, only `;`, trailing `;`, `FREQ` missing, non-ASCII digits, signs, leading zeros, 4 KB cap.
2. Validation: every RFC prohibition has one passing and one failing test.
3. RFC examples: 38 cases, expected dates copied from RFC (HOURLY example uses the corrected UNTIL, erratum 3883).
4. Calendar: 1900/2000/2100 leap rules, Feb 29 yearly, 53-week years (2020, 2026, 2032), BYYEARDAY -366 in non-leap year, week 1 containing Jan 4 across WKST values.
5. BYSETPOS: each FREQ, positive and negative, out of range, with duplicates, with WKST, first period truncated by DTSTART.
6. Time zones: New York, London, Sydney, Lord Howe, Asia/Kolkata, Pacific/Apia 2011 skipped day, floating, UTC; gap and overlap; DAILY at 02:30 across spring forward does not drift (Kibana bug).
7. Hostile: 1 MB input, huge COUNT/INTERVAL, 10**100, negative, zero, impossible rules (Feb 30, BYWEEKNO=53 with BYDAY impossible), repeated BYHOUR values (OOM case), unicode, NUL, `../` in zone name, dtstart year 1 and 9999, UNTIL before DTSTART.
8. Budget: impossible rule stops in under 2 seconds with `BudgetExceededError` or empty result by documented rule.
9. Properties (seeded random): strictly increasing, no duplicates, >= dtstart, within UNTIL, length <= COUNT, parse -> to_text -> parse is stable, every bad string raises only `RecurError`.
10. Differential: random valid rules, compare engine vs brute-force reference (must match 100%), and vs dateutil (mismatches listed and classified, not hidden).
11. CLI: normal run, bad rule message quality, exit codes.

## Build order (vertical slice first)
1. Hour 0-1: repo scaffold, errors, model, tokenizer, parser (valid + invalid tests).
2. Hour 1-4: calendar_math, DAILY and WEEKLY engine, RFC examples 1-11 passing, first CLI.
3. Hour 4-12: MONTHLY and YEARLY with all BY parts, BYSETPOS, RFC examples 12-32, brute-force reference, first differential run. Commit and push a working slice by hour 12.
4. Hour 12-30: zones and DST, EXDATE/RDATE, budget, hostile suite, divergence report.
5. Hour 30-48: HOURLY/MINUTELY/SECONDLY (stage 2), explain/why, CLI polish, CI workflow.
6. Hour 48-60: README claim table, DECISIONS, fresh-clone test on a clean venv and on Windows, review for AI-use disclosure.
7. Hour 60-68: final differential and fuzz long run, tidy code, video or demo link.
8. By Mon 12:00 UTC: submit. Then only fixes and resubmit.

## Definition of done per stage
Tests pass with `pytest -q`, no raw exception type other than `RecurError` leaks from fuzz run, README row added for each claim, commit pushed.
