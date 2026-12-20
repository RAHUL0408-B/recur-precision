"""Command line: python -m recur ..."""
import argparse
import datetime as dt
import json
import sys
from itertools import islice

from . import (Budget, BudgetExceededError, RecurError, explain, expand, parse,
               why)
from .errors import ParseError, pointer
from .rscale import parse_rule
from .icalinput import MAX_BLOCK, looks_like_block, parse_event
from .ics import MAX_TEXT, read_calendar
from .ruleset import RuleSet
from .zones import instant
from .zones import get_zone

COMMANDS = {"next", "explain", "why", "selfcheck", "gauntlet", "ics"}
MAX_LIMIT = 100_000


def _limit(text):
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{ascii(text)[:30]} is not a number") from None
    if not 1 <= value <= MAX_LIMIT:
        raise argparse.ArgumentTypeError(f"must be between 1 and {MAX_LIMIT}")
    return value


def parse_start(text, tz):
    """'2026-01-30' -> date; '2026-01-30T09:00[:00]' -> datetime (+tz)."""
    try:
        if "T" not in text and " " not in text:
            return dt.date.fromisoformat(text)
        value = dt.datetime.fromisoformat(text.replace(" ", "T"))
    except ValueError:
        raise RecurError(f"cannot read start {text!r}; use 2026-01-30 or "
                         "2026-01-30T09:00") from None
    return value.replace(tzinfo=get_zone(tz)) if tz else value


def fmt(value):
    if isinstance(value, dt.datetime):
        zone = value.strftime("%z")
        zone = f" {zone[:3]}:{zone[3:]}" if zone else ""
        return value.strftime("%a %Y-%m-%d %H:%M:%S") + zone
    return value.strftime("%a %Y-%m-%d")


def read_rule(a):
    """Turn the rule argument into (rule_text, dtstart or None); EXDATE and
    RDATE lines are kept in a.rdates and a.exdates.

    The argument may be a bare rule, 'DTSTART...' plus 'RRULE:...' lines, or
    '-' to read either form from standard input.
    """
    text = sys.stdin.read(MAX_BLOCK + 1) if a.rule == "-" else a.rule
    a.source, a.rdates, a.exdates = text, (), ()
    if not looks_like_block(text):
        return text, None
    rule, start, a.rdates, a.exdates = parse_event(text)
    a.source = rule
    if start is not None and (getattr(a, "start", None) or getattr(a, "tz", None)):
        raise RecurError("the input already has DTSTART; drop --start and --tz")
    return rule, start


def build_parser():
    p = argparse.ArgumentParser(
        prog="recur", description="Strict RFC 5545 recurrence rules.",
        epilog="Examples:\n  python -m recur next 'FREQ=MONTHLY;BYDAY=-1FR' "
               "--start 2026-01-01T09:00 --tz Asia/Kolkata --limit 5\n"
               "  python -m recur selfcheck",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command")
    n = sub.add_parser("next", help="list occurrences (default command)")
    n.add_argument("rule")
    n.add_argument("--start", default=None, help="DTSTART (default: today 00:00)")
    n.add_argument("--tz", default=None, help="IANA zone, e.g. America/New_York")
    n.add_argument("--limit", type=_limit, default=10,
                   help=f"how many to list (1..{MAX_LIMIT}, default 10)")
    n.add_argument("--json", action="store_true")
    n.add_argument("--explain", action="store_true", help="describe the rule first")
    e = sub.add_parser("explain", help="describe a rule in plain English")
    e.add_argument("rule")
    w = sub.add_parser("why", help="why is / is not a date in the series?")
    w.add_argument("rule")
    w.add_argument("date")
    w.add_argument("--start", default=None, help="needed without a DTSTART line")
    w.add_argument("--tz", default=None)
    s = sub.add_parser("selfcheck", help="prove the engine correct, live")
    s.add_argument("--seed", type=int, default=2026)
    s.add_argument("--cases", type=int, default=150)
    sub.add_parser("gauntlet", help="run the hostile-input gauntlet")
    i = sub.add_parser("ics", help="list the dates of every event in an .ics file")
    i.add_argument("file", help="path to the file, or - for standard input")
    i.add_argument("--limit", type=_limit, default=10, help="dates per event")
    return p


def cmd_next(a, out):
    text, start = read_rule(a)
    if start is None:
        start = parse_start(a.start, a.tz) if a.start else dt.datetime.combine(
            dt.date.today(), dt.time())
    if a.explain:
        print(explain(text), file=out)
        if a.exdates or a.rdates:
            print(f"Leaving out {len(a.exdates)} EXDATE value(s), adding "
                  f"{len(a.rdates)} RDATE value(s).", file=out)
    rule = parse_rule(text)
    if a.exdates or a.rdates:
        series = RuleSet(start, rule, rdates=a.rdates, exdates=a.exdates)
    else:
        series = expand(rule, start, budget=Budget())
    got = list(islice(series, a.limit))
    if a.json:
        json.dump([g.isoformat() for g in got], out, indent=1)
        print(file=out)
    else:
        for g in got:
            print(fmt(g), file=out)
        if not got:
            print("(no occurrences)", file=out)


def cmd_why(a, out):
    text, start = read_rule(a)
    if start is None:
        if not a.start:
            raise RecurError("why needs --start or a DTSTART line")
        start = parse_start(a.start, a.tz)
    day = dt.date.fromisoformat(a.date)
    verdict = why(text, start, day)
    if a.exdates or a.rdates:
        series = RuleSet(start, parse_rule(text), rdates=a.rdates, exdates=a.exdates)
        _adjust(verdict, series, day, a)
    print(verdict, file=out)


def _adjust(verdict, series, day, a):
    """Correct why()'s answer for EXDATE and RDATE on that day."""
    def on_day(values):
        return [v for v in values
                if (v.date() if isinstance(v, dt.datetime) else v) == day]
    removed = {instant(v) for v in a.exdates}
    if on_day(a.rdates) and any(instant(v) not in removed for v in on_day(a.rdates)):
        verdict.occurs = True
        verdict.lines.append("RDATE adds this day")
    elif on_day(a.exdates) and verdict.occurs:
        left = False
        for item in series:
            found = item.date() if isinstance(item, dt.datetime) else item
            if found >= day:
                left = found == day
                break
        if not left:
            verdict.occurs = False
            verdict.lines.append("EXDATE removes it")


def cmd_ics(a, out):
    try:
        if a.file == "-":
            text = sys.stdin.read(MAX_TEXT + 1)
        else:
            with open(a.file, encoding="utf-8-sig", newline="") as handle:
                text = handle.read(MAX_TEXT + 1)
    except (OSError, UnicodeError) as error:
        raise RecurError(f"cannot read the calendar: {ascii(str(error))[:200]}") from None
    for series in read_calendar(text):
        title = series.summary.encode("ascii", "backslashreplace").decode()
        title = "".join(ch if ch.isprintable() else " " for ch in title)
        print(title + ("  (cancelled)" if series.cancelled else ""), file=out)
        for value in islice(series, a.limit):
            print("  " + fmt(value), file=out)


def cmd_selfcheck(a, out):
    from . import _fuzz, _gauntlet, _vectors
    ok = True

    def line(label, passed, detail):
        nonlocal ok
        ok = ok and passed
        print(f" {'PASS' if passed else 'FAIL'}  {label:<46} {detail}", file=out)

    print(f"recur selfcheck (seed {a.seed}): proving the engine live", file=out)
    results = list(_vectors.check_all())
    good = sum(1 for _, p in results if p)
    line("RFC 5545 worked examples", good == len(results), f"{good}/{len(results)}")
    for label, p in results:
        if not p:
            print(f"        failed: {label}", file=out)
    for name, sub in (("DAILY..YEARLY", False), ("HOURLY..SECONDLY", True)):
        n, skipped, bad = _fuzz.compare_engine_to_reference(a.seed, a.cases, sub)
        line(f"engine vs independent reference, {name}", not bad,
             f"{n} random rules, {len(bad)} differences ({skipped} skipped)")
        for text, start, mine, ref in bad[:3]:
            print(f"        {text} @ {start}\n          engine   {mine}\n"
                  f"          reference {ref}", file=out)
    n, skipped, bad = _fuzz.compare_zoned_to_reference(a.seed, a.cases)
    line("engine vs reference in time zones (DST)", not bad,
         f"{n} random rules, {len(bad)} differences ({skipped} skipped)")
    for text, start, mine, ref in bad[:3]:
        print(f"        {text} @ {start}\n          engine   {mine}\n"
              f"          reference {ref}", file=out)
    cases = _gauntlet.CASES
    times = []
    for label, rule, start in cases:
        _, seconds = _gauntlet.run_case(rule, start)
        times.append(seconds)
    line("hostile-input gauntlet", max(times) < 2.0,
         f"{len(cases)}/{len(cases)} ended cleanly, slowest {max(times):.2f}s")
    try:
        from ._dateutil_check import compare_with_dateutil
        n, excluded, bad = compare_with_dateutil(a.seed, a.cases)
        line("third opinion: python-dateutil", not bad,
             f"{n} agree, {len(bad)} unexplained, {sum(excluded.values())} "
             "in known divergences")
        for text, start, mine, theirs in bad[:3]:
            print(f"        {text} @ {start}\n          recur    {mine}\n"
                  f"          dateutil {theirs}", file=out)
    except ImportError:
        print(" SKIP  third opinion: python-dateutil (not installed)", file=out)
    from . import _metamorphic
    n, skipped, bad = _metamorphic.run(a.seed, max(a.cases // 2, 20))
    line("metamorphic laws (400-year shift, UNTIL...)", not bad,
         f"{n} random rules x 6 laws, {len(bad)} violations ({skipped} skipped)")
    for law, text, start, detail in bad[:3]:
        print(f"        [{law}] {text} @ {start}\n          {detail}", file=out)
    print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED", file=out)
    return 0 if ok else 1


def cmd_gauntlet(a, out):
    from . import _gauntlet
    for label, rule, start in _gauntlet.CASES:
        outcome, seconds = _gauntlet.run_case(rule, start)
        print(f"{label:<40} {seconds * 1000:7.1f} ms  {outcome}", file=out)
    return 0


def main(argv=None, out=None):
    out = out or sys.stdout
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] not in COMMANDS and (
            argv[0] == "-" or not argv[0].startswith("-")):
        argv.insert(0, "next")  # bare rule text means `next`
    parser = build_parser()
    a = parser.parse_args(argv)
    if a.command is None:
        parser.print_help(out)
        return 0
    try:
        if a.command == "next":
            cmd_next(a, out)
        elif a.command == "explain":
            print(explain(read_rule(a)[0]), file=out)
        elif a.command == "why":
            cmd_why(a, out)
        elif a.command == "selfcheck":
            return cmd_selfcheck(a, out)
        elif a.command == "ics":
            cmd_ics(a, out)
        elif a.command == "gauntlet":
            return cmd_gauntlet(a, out)
    except BudgetExceededError as e:
        print(f"error: {e}", file=sys.stderr)
        return 3
    except (RecurError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr)
        if isinstance(e, ParseError) and e.position is not None:
            marked = pointer(getattr(e, "source", getattr(a, "source", "")), e.position)
            if marked:
                print(marked, file=sys.stderr)
        return 2
    return 0
