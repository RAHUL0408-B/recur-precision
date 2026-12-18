# RFC 5545 notes for the build (planning doc)

Source: rfc-editor.org RFC 5545 sections 3.3.5, 3.3.10, 3.8.5.3 and the errata page, read via a fetch agent. The agent could only paraphrase (125-char quote limit), so wording is NOT verbatim. Before writing any README claim, re-open the RFC section and check it. Expected dates for the RFC examples must be copied from the RFC itself when the tests are written.

## Grammar (ranges)
- Parts are unordered, each at most once, FREQ required. UNTIL and COUNT may not both appear.
- FREQ: SECONDLY MINUTELY HOURLY DAILY WEEKLY MONTHLY YEARLY. INTERVAL: positive integer, default 1. COUNT: positive integer.
- BYSECOND 0-60, BYMINUTE 0-59, BYHOUR 0-23, BYMONTH 1-12.
- BYMONTHDAY +-1..31, BYYEARDAY +-1..366, BYWEEKNO +-1..53, BYSETPOS +-1..366.
- BYDAY: weekday SU MO TU WE TH FR SA, optional signed ordinal 1..53 (only MONTHLY/YEARLY).
- WKST default MO.

## Semantic rules
1. DTSTART is the first instance and counts as occurrence 1 for COUNT. Missing BYxxx info comes from DTSTART (e.g. FREQ=YEARLY;BYMONTH=1 uses DTSTART's day and time). DTSTART not matching the rule: RFC says "undefined" (decision needed, see below).
2. UNTIL is inclusive. Its type must match DTSTART: floating DTSTART -> floating UNTIL; UTC or TZID DTSTART -> UTC UNTIL. (Erratum 4414 removes one sentence about DATE-TIME needing UTC; still keep strict mismatch check, documented.)
3. BYSECOND/BYMINUTE/BYHOUR with DATE (no time) DTSTART: RFC says receivers must ignore. Our decision: reject in strict mode, state it.
4. BYDAY ordinal forbidden unless MONTHLY/YEARLY; forbidden with YEARLY+BYWEEKNO.
5. BYMONTHDAY not with WEEKLY. BYYEARDAY not with DAILY/WEEKLY/MONTHLY. BYWEEKNO only YEARLY.
6. BYWEEKNO: ISO 8601 style, week starts on WKST, week 1 has at least 4 days in the year. Week 53 exists only in some years.
7. BYSETPOS selects within the set of ONE interval period, needs at least one other BYxxx part. Applied after all other BY parts, then COUNT/UNTIL.
8. Processing order: BYMONTH, BYWEEKNO, BYYEARDAY, BYMONTHDAY, BYDAY, BYHOUR, BYMINUTE, BYSECOND, BYSETPOS, then COUNT/UNTIL.
9. Invalid dates (Feb 30) are ignored and not counted. Nonexistent local times (DST gap) are NOT ignored (erratum 4271, technical, verified): handle per 3.3.5.
10. Duplicate instances count once (e.g. BYMONTHDAY=1,-1 in a 1-day month).
11. WKST matters for WEEKLY with INTERVAL>1 and BYDAY, and for YEARLY+BYWEEKNO (RFC example 37: WKST=MO gives Aug 5,10,19,24; WKST=SU gives Aug 5,17,19,31).

## Expand / Limit table
| BYxxx | SEC | MIN | HOUR | DAY | WEEK | MONTH | YEAR |
|---|---|---|---|---|---|---|---|
| BYMONTH | L | L | L | L | L | L | E |
| BYWEEKNO | - | - | - | - | - | - | E |
| BYYEARDAY | L | L | L | - | - | - | E |
| BYMONTHDAY | L | L | L | L | - | E | E |
| BYDAY | L | L | L | L | E | note1 | note2 |
| BYHOUR | L | L | L | E | E | E | E |
| BYMINUTE | L | L | E | E | E | E | E |
| BYSECOND | L | E | E | E | E | E | E |
| BYSETPOS | L | L | L | L | L | L | L |
(L = limit, E = expand, - = must not be used)
- Note 1 (MONTHLY BYDAY): limit if BYMONTHDAY present, else expand within the month.
- Note 2 (YEARLY BYDAY), after erratum 3747: limit if BYYEARDAY or BYMONTHDAY present; otherwise expand. Where the expansion window is, errata 1913/3779: with BYMONTH present, ordinals count within the month; with BYMONTH absent, within the year. (1913 and 3779 word the BYWEEKNO clause differently; 3779 is later. Check the RFC erratum text directly when coding.)

## Time zones (3.3.5)
- Floating: no Z, no TZID; not DST-affected.
- UTC: trailing Z; never with TZID.
- TZID local: ambiguous time (overlap) means the FIRST occurrence (America/New_York 2007-11-04 01:30 = EDT). Nonexistent time (gap) uses the offset BEFORE the gap (2007-03-11 02:30 = 03:30 EDT).
- Leap second 60 only for real positive leap seconds; treat as 59 if unsupported.
- Our policy: exactly the RFC's, and every occurrence is computed from DTSTART's wall-clock, never from the previous result.

## Verified errata that matter
1913, 3779 (BYDAY yearly offset wording), 3747 (table note 2), 4414 (UNTIL sentence), 4271 (nonexistent times not ignored), 3883 (hourly example UNTIL should be 19970902T210000Z, so example 33 as printed is wrong). No verified erratum read touches BYSETPOS or WKST. Some rejected errata were only seen via a model summary: treat as unconfirmed. Related RFCs: 7529 (non-Gregorian RSCALE, out of scope).

## RFC worked examples (to turn into tests, 38 found in 3.8.5.3)
All use America/New_York. Starting points and rules (expected dates to be copied from the RFC at test time):
1 DAILY;COUNT=10 | 2 DAILY;UNTIL=19971224T000000Z | 3 DAILY;INTERVAL=2 | 4 DAILY;INTERVAL=10;COUNT=5 | 5 YEARLY;UNTIL=20000131T140000Z;BYMONTH=1;BYDAY=all days | 6 WEEKLY;COUNT=10 | 7 WEEKLY;UNTIL=... | 8 WEEKLY;INTERVAL=2;WKST=SU | 9 WEEKLY;BYDAY=TU,TH | 10 WEEKLY;INTERVAL=2;BYDAY=MO,WE,FR | 11 WEEKLY;INTERVAL=2;COUNT=8;BYDAY=TU,TH | 12-13 MONTHLY;BYDAY=1FR | 14 MONTHLY;INTERVAL=2;BYDAY=1SU,-1SU | 15 MONTHLY;BYDAY=-2MO | 16 MONTHLY;BYMONTHDAY=-3 | 17 BYMONTHDAY=2,15 | 18 BYMONTHDAY=1,-1 | 19 INTERVAL=18;BYMONTHDAY=10..15 | 20 MONTHLY;INTERVAL=2;BYDAY=TU | 21 YEARLY;BYMONTH=6,7 | 22 YEARLY;INTERVAL=2;BYMONTH=1,2,3 | 23 YEARLY;INTERVAL=3;BYYEARDAY=1,100,200 | 24 YEARLY;BYDAY=20MO | 25 YEARLY;BYWEEKNO=20;BYDAY=MO | 26 YEARLY;BYMONTH=3;BYDAY=TH | 27 YEARLY;BYDAY=TH;BYMONTH=6,7,8 | 28 MONTHLY;BYDAY=FR;BYMONTHDAY=13 + EXDATE | 29 MONTHLY;BYDAY=SA;BYMONTHDAY=7..13 | 30 YEARLY;INTERVAL=4;BYMONTH=11;BYDAY=TU;BYMONTHDAY=2..8 | 31 MONTHLY;COUNT=3;BYDAY=TU,WE,TH;BYSETPOS=3 | 32 MONTHLY;BYDAY=MO..FR;BYSETPOS=-2 | 33 HOURLY;INTERVAL=3 (use corrected UNTIL, erratum 3883) | 34-36 MINUTELY examples | 37 WEEKLY;INTERVAL=2;COUNT=4;BYDAY=TU,SU with WKST=MO vs SU | 38 MONTHLY;BYMONTHDAY=15,30;COUNT=5 (Feb 30 skipped).

## Decisions I must take and document in the README
1. DTSTART not matching the rule: RFC says undefined. Policy: DTSTART is always output as the first instance (RFC says it counts), and report it distinctly. Decide and test.
2. Strict rejection vs ignore for BYHOUR etc. with a DATE DTSTART.
3. COUNT with UNTIL: reject (RFC grammar forbids).
4. Which of errata 1913/3779 wording to follow for YEARLY BYDAY (cross-check with dateutil and my brute-force reference).
5. Leap second 60 in BYSECOND: accept the value, treat as 59 and say so.
