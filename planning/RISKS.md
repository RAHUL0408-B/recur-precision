# Risk and vulnerability review (planning doc, written before kickoff)

Evidence level: R = read in a source this session, but from third-party issue trackers/repos (not verified against the RFC text); I = my own judgment. Verify every R item against RFC 5545 s3.3.10 and RFC errata during the build before relying on it.

## A. Correctness risks (can lose the Precision lane)
| # | Risk | Evidence | Defence |
|---|---|---|---|
| A1 | dateutil is not a perfect oracle. Reported deviations: BYSETPOS applied to a truncated first period; WEEKLY+BYSETPOS starting mid-week; open week-number issue; quoted TZID silently dropped; UNTIL must be UTC when DTSTART is zoned | R | Three independent checks, not one: (1) RFC's own worked examples, (2) my own slow brute-force reference (scan every day, apply every BY rule literally), (3) dateutil as a third opinion. Disagreement is classified, never blindly copied. |
| A2 | DST gap (nonexistent local time) and overlap (ambiguous time) | R | Write the policy in README: nonexistent time moves forward by the gap and still counts as an occurrence; ambiguous time uses the first (pre-transition) occurrence. Test every zone type: US, Europe, Lord Howe (30 min DST), Asia/Kolkata (no DST), a zone that skipped a whole day (Pacific/Apia 2011). |
| A3 | UNTIL semantics: inclusive; must be UTC when DTSTART is zoned; may not match the pattern; two instants can share one wall-clock label | R | Dedicated tests for each. Error with a clear message when UNTIL form and DTSTART form do not match. |
| A4 | WKST default is Monday; wrong default breaks INTERVAL>1 WEEKLY and BYWEEKNO | R | Default MO, tests that show WKST=MO vs SU giving different results (RFC example). |
| A5 | BYDAY ordinals only legal for MONTHLY/YEARLY; BYSETPOS needs another BYxxx; combos forbidden by the RFC | R | Strict validation table, one test per forbidden combo, one error type each. |
| A6 | "31st" rules skip short months, do not clamp | R | Tests for 29/30/31 and Feb 29 on non-leap years, YEARLY Feb 29 (every 4 years, century rules 1900/2000). |
| A7 | COUNT and UNTIL together: RFC forbids; implementations disagree | R | Reject with a clear error (strict), documented as a choice. |
| A8 | Week 53 years, BYYEARDAY -366, BYWEEKNO negative | I | Tests for 2020, 2026, 2032 (53-week years). |
| A9 | Year range: datetime supports 1..9999 only | I | Expansion stops cleanly at year 9999, no OverflowError leaking. |

## B. Security and resource risks (hostile input from judges)
| # | Risk | Evidence | Defence |
|---|---|---|---|
| B1 | Impossible rule (e.g. FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=30) loops forever or freezes for minutes; other libraries have had exactly this bug | R | Hard bounds: max periods scanned without a match, max year horizon, max total work. Raises `NoOccurrenceError`/stops cleanly. Test with a timeout. |
| B2 | Huge COUNT (10**12), huge INTERVAL, 1 MB rule string | I | Lazy generator, never builds a list unless asked; input length cap (e.g. 4 KB); numeric range limits with clear errors. |
| B3 | Parser ReDoS | I | No backtracking regex on user input. Split on `;` and `=` by hand, whitelist each token. |
| B4 | Raw crash (KeyError, IndexError, OverflowError, ZeroDivisionError) instead of a clean error | I | One exception base class `RecurError`; fuzz test asserts that every random bad string either parses or raises `RecurError`, never anything else. |
| B5 | Duplicate keys, unknown keys, lowercase, whitespace, NUL, unicode digits (e.g. Arabic-Indic digits accepted by `int()`) | I | Strict ASCII-digit check before int(); duplicates rejected; case policy documented. |
| B6 | Time zone name injection (path traversal like `../../etc/passwd` via ZoneInfo key) | I | Validate the tz name against a regex plus `zoneinfo.available_timezones()` before use. |
| B7 | Secrets in repo | I | `.gitignore`, a test/CI grep for key patterns, no API keys needed at all (the project has no network). |
| B8 | Supply chain: runtime deps | I | Zero runtime dependencies. Only tzdata on Windows (documented), dateutil and pytest in tests only. |

## C. Usability and reliability
| # | Risk | Defence |
|---|---|---|
| C1 | Judge cannot run it | One-line setup: `pip install -r requirements.txt` then `pytest -q`. Test on a fresh venv and on a fresh clone, Windows and Linux. |
| C2 | Windows has no tz database | `tzdata` pinned in requirements, clear error message if missing. |
| C3 | Unhelpful errors | Every error shows the bad token, position, and a hint, e.g. `BYMONTHDAY=0 is invalid: must be 1..31 or -31..-1`. |
| C4 | Hard to see what it does | CLI prints dates plus a short "why" per result; `--explain` prints the rule in plain English. |
| C5 | Python version drift | Support 3.9+ if cheap (zoneinfo exists from 3.9), CI matrix 3.9, 3.11, 3.13 via GitHub Actions. Test locally on 3.14. |
| C6 | Flaky tests (random fuzz) | Fixed seed by default, seed printed on failure, `--seed` option; a second larger fuzz run is optional. |
| C7 | Slow test suite | Keep default `pytest -q` under ~30 seconds; heavy fuzz behind a marker. |

## D. Rules and process risks
- Code before kickoff = disqualification risk. Rule of thumb: this file, PLAN.md and an empty repo only.
- Third-party conformance corpora (found: `rruleref`, others) are unverified and "pre-existing". Do not copy them. Use the RFC's own examples and my own cases; cite sources.
- AI use must be disclosed in README, and someone must be able to explain every part of the code.
- 72h fatigue and exams: ship a working vertical slice by hour 12, then widen. Never leave main broken; commit small.
- Submit early (target Monday 12:00 UTC); resubmission allowed.

## E. Decision changes from this review
1. Add my own brute-force reference implementation as test oracle (A1).
2. Add a hard work bound and a `RecurError` base class from day one (B1, B4).
3. Hand-written tokenizer instead of regex (B3, B5).
4. Choose strict behaviour on ambiguous RFC points (A7) and document each in README "Decisions".
5. Plan a small GitHub Actions workflow so the repo shows a green check on a clean machine (C1, C5).
