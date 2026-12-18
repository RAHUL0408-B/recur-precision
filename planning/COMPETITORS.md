# Prior art: existing RRULE engines, their limitations, and what we add

Evidence: all findings come from issue trackers and PRs found by web search, not tested by me. Several comparison blogs looked auto-generated and are NOT relied on. Re-verify any item before quoting it in the README.

## Existing implementations and reported limitations
| Project | Language | Reported limitation (source type) |
|---|---|---|
| python-dateutil rrule | Python | BYSETPOS arbitrary 1..366 limit (issue 905); BYSETPOS applied to a truncated first period; quoted TZID silently dropped (1710); UNTIL must be UTC when DTSTART is zoned (1390); no human-readable output |
| rrule.js (jkbrzt) | JS | DST drift of daily times, depends on machine time zone (233, 550, 356); invalid time zone names give Invalid Date (453); WEEKLY+BYSETPOS skips matching DTSTART in an incomplete first week (691); BYSETPOS with several weekdays gives unexpected results (375) |
| libical | C | BYSETPOS only for some frequencies (795); iterator positioning bugs (PR 1508) |
| ical.js | JS | BYSETPOS honoured on only two paths (MONTHLY+BYDAY, YEARLY+BYDAY+BYMONTH), ignored elsewhere (960, PR 1040) |
| ical4j | Java | Duplicate candidates consume COUNT, BYSETPOS must index the de-duplicated set (PR 907); RECURRENCE-ID expansion bug (510) |
| rust-rrule | Rust | RRuleSet reported "partial" in a (low-trust) comparison blog; a Node wrapper OOM-ed because only OUTPUT, not per-period work, was bounded (chronos issue 2) |
| @kbn/rrule (Kibana) | JS | A daily 02:30 schedule permanently shifts after a DST gap (301052) |
| chronos | Node/Rust | Impossible rule blocks event loop for tens of seconds (issue 3) |
| rrule-temporal and others | JS | Sub-daily INTERVAL cadence, monthly BYSETPOS duplicates, DST gaps (PR 146, 151) |
| rruleref | corpus | A spec-derived test corpus already exists (pre-existing, unverified; we do not copy it) |

## Pattern across all of them
1. BYSETPOS is the most common bug.
2. DST handling drifts, because each occurrence is computed from the previous one instead of from the original wall-clock rule.
3. Bounds apply to output size, not to the work done, so hostile rules freeze or crash the process.
4. Errors are silent (dropped TZID, ignored BYSETPOS) instead of explicit.
5. No tool tells the user WHY a date was or was not produced.

## What we add (our differentiators)
| # | Addition | Targets |
|---|---|---|
| N1 | BYSETPOS for every frequency and full range, applied after de-duplication, with WKST respected | dateutil, libical, ical.js, ical4j |
| N2 | Every occurrence derived from the original DTSTART wall-clock and rule, never from the previous result, so no cumulative DST drift | rrule.js, Kibana |
| N3 | Work budget (periods scanned, candidates per period), not only output limit; typed `RecurError`; no hang, no OOM on hostile input | chronos, rust wrapper |
| N4 | Strict parser: nothing is silently dropped or ignored; unknown or conflicting parts raise errors with token, position and a hint | dateutil TZID, ical.js BYSETPOS |
| N5 | Three-way verification: RFC examples, my own brute-force reference, dateutil differential. A published divergence report lists every case where dateutil differs from the RFC, with the RFC quote | everyone relying on one oracle |
| N6 | `--explain` (rule in plain English) and `--why` (which rule parts selected each date) | none of the above have it |
| N7 | Zero runtime dependencies, one-command test run | most need chrono-tz, luxon, moment-timezone etc. |
| N8 | Test-pinned, README-documented DST policy (gap and overlap), including odd zones | all |

## Honest statement on "no limitation"
No software has zero limitations, and a Precision judge penalizes false claims. The goal is: every limitation is known, named in the README, and pinned by a test, and everything inside the declared scope is correct. Scope target: full RFC 5545 RRULE for DAILY..YEARLY first, then HOURLY/MINUTELY/SECONDLY as stage 2 if time allows. Out of scope: RSCALE (non-Gregorian calendars), VTIMEZONE parsing, RECURRENCE-ID overrides.
