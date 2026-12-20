# Decisions where RFC 5545 is silent, ambiguous or contradicted by an erratum

Every decision is pinned by a test. "RFC" means RFC 5545 section 3.3.10 unless noted.

| # | Question | Decision | Test |
|---|---|---|---|
| 1 | DTSTART does not match the rule (RFC: "undefined") | Do not invent an occurrence. Only dates the rule produces are returned. `RuleSet(include_dtstart=True)` adds DTSTART explicitly. | `test_ruleset.py::test_dtstart_not_synchronized_is_not_added_by_default` |
| 2 | COUNT and UNTIL together | Rejected (the RFC grammar forbids it). | `test_hostile.py::test_forbidden_combinations_each_rejected` |
| 3 | BYHOUR/BYMINUTE/BYSECOND with a DATE start (RFC: receivers must ignore) | Rejected with an error, so nothing is silently ignored. | `test_zones_dst.py::test_until_and_date_type_mismatches_rejected` |
| 4 | UNTIL type must match DTSTART | Strict: date/date, floating/floating, zoned/UTC (ends in Z). Mismatch is an error, not a guess. | same test |
| 5 | Invalid dates (30 February) and nonexistent times | Invalid dates are skipped and not counted (RFC). Nonexistent local times are NOT skipped: erratum 4271 says to use 3.3.5, the pre-gap offset. If a rule can never match (e.g. 30 Feb in every allowed month) it is rejected up front. | `test_rfc_examples.py::test_ex38...`, `test_zones_dst.py::test_gap_*`, `test_hostile.py::test_impossible_*` |
| 6 | BYSETPOS and DTSTART in the middle of the first period | The set is built for the WHOLE period, positions are chosen, then dates before DTSTART are dropped. "The first weekday of the month" is a property of the month, so it must not become the 15th because the series starts on the 15th. | `test_differential.py` (engine = reference); D5 in DIVERGENCES.md |
| 7 | A time that happens twice (clocks go back) | The first occurrence (RFC 3.3.5). | `test_zones_dst.py::test_rfc_overlap_example_first_occurrence` |
| 8 | A time that does not exist (clocks go forward) | Use the offset before the gap, so 02:30 shows as 03:30 (RFC 3.3.5). The next day is 02:30 again: no drift. | `test_zones_dst.py::test_gap_uses_pre_gap_offset_and_does_not_drift` |
| 9 | Two instants that resolve to the same moment (Samoa skipped 30 Dec 2011) | Count once, keep order. | `test_zones_dst.py::test_skipped_day_samoa_2011_no_duplicates_and_increasing` |
| 10 | HOURLY/MINUTELY/SECONDLY across DST | Step in exact elapsed time (UTC), so no repeated or skipped hour. Both 01:30s of a fall-back night appear once each. | `test_subdaily.py::test_hourly_fall_back_visits_both_1_30_once_each` |
| 11 | BYWEEKNO without a weekday | The weekday of DTSTART (RFC: missing parts come from DTSTART). | D2 |
| 12 | Week numbers | Week 1 has at least four days in the year; weeks start on WKST (default MO). Negative numbers count from the end of the week-year of the day itself. Checked against Python's `isocalendar()` for 1900-2100. | `test_calendar_math.py` |
| 13 | YEARLY BYDAY with a number | Counted inside the month when BYMONTH is present, otherwise inside the year (errata 1913/3779 agree on this reading). Not allowed together with BYWEEKNO. | `test_rfc_examples.py` ex24, ex26, ex27 |
| 14 | Leap second `BYSECOND=60` | Accepted and treated as 59 (RFC 3.3.5 allows this for implementations without leap seconds). | `test_subdaily.py::test_leap_second_value_60_is_accepted_as_59` |
| 15 | Rule text case, spaces, prefix | Names and values are case-insensitive, an optional `RRULE:` prefix is accepted, spaces and control characters are rejected. | `test_parser.py` |
| 16 | Digits | ASCII 0-9 only. `int()` would accept Arabic-Indic and full-width digits. | `test_parser.py` (Arabic-Indic, full-width cases) |
| 17 | Size limits | Rule text up to 4096 characters, numbers up to 9 digits. | `test_hostile.py::test_one_megabyte_rule_rejected_quickly` |
| 18 | Work bound | At most 400,000 candidate days examined without finding a result, then `BudgetExceededError` (exit code 3). The user can raise it with `Budget(max_idle_work=...)`. Output size is not the only bound. | `test_hostile.py`, `test_cli.py` |
| 19 | Year range | 1 to 9999; the series ends cleanly at year 9999, no OverflowError. | `test_hostile.py::test_start_in_year_9999_and_1` |
| 20 | Errors | Everything raised derives from `RecurError`. Fuzzing asserts that no other exception type can escape. | `test_hostile.py::test_random_garbage_never_leaks_other_exceptions` |
| 21 | Unreachable BYSETPOS | With DAILY or WEEKLY the set in one period has at most 1 or 7 days times the BYHOUR/BYMINUTE/BYSECOND counts. A BYSETPOS beyond that is rejected up front ("can never match") instead of searching until the work budget runs out (about 1 s). | `test_hostile.py::test_unreachable_setpos_is_rejected_at_once` |
| 22 | `why` never guesses | An invalid rule raises the same error as `expand`. If more than 200,000 occurrences lie before the asked day it raises `BudgetExceededError` instead of answering NO. | `test_extremes.py` |
| 23 | Ends of the calendar | Years 1 and 9999 work, including weeks that stick out of the range and `UNTIL=99991231`. A sub-daily series whose start cannot be expressed in UTC is refused with a clear error. | `test_extremes.py`, `test_extreme_fuzz.py` |
| 24 | EXDATE and RDATE lines | Read with DTSTART. EXDATE wins over RDATE and the rule; excluded dates still count toward COUNT. RDATE periods and unknown properties are refused. | `test_icalinput.py`, `test_ruleset.py` |
| 25 | A TZID in an .ics file that is also defined by VTIMEZONE | An IANA name uses the IANA database (maintained, full history). The file's VTIMEZONE is used only for other names. | `test_ics.py::test_iana_tzid_needs_no_vtimezone`, `test_custom_zone_*` |
| 26 | Moved and cancelled occurrences | RECURRENCE-ID replaces that instant; STATUS:CANCELLED removes it. An override without its event is listed on its own. Two changes for one instant, or a different kind of time, are errors. | `test_ics.py` |
| 27 | `RANGE=THISANDFUTURE` | Later dates move by the same wall-clock amount (9:00 to 10:00 stays 10:00 after a clock change). A later range replaces an earlier one; a single-date change wins over a range. Moves over a year are refused. EXRULE, removed from RFC 5545, is refused. An RDATE period adds its start. | `test_ics.py::test_this_and_future_*`, `test_rdate_periods_add_their_start` |
| 28 | Unknown properties in an .ics file (LOCATION, alarms...) | Skipped: they do not change when an event starts. (A pasted block of single lines still refuses unknown lines.) | `test_ics.py::test_folded_lines_quoted_parameters_and_alarms` |
| 29 | RFC 7529 RSCALE | Only calendars that are exact arithmetic (checked against ICU), and only yearly or monthly rules by month and day. Chinese needs astronomy and is refused: a guess would be a wrong date. A date moved by SKIP onto an existing one counts once (the RFC does not say). | `test_rscale.py` |
