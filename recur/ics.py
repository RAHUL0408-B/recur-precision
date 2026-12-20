"""Read a whole .ics calendar file and list when its events happen.

Handles VEVENT (DTSTART, RRULE, RDATE, EXDATE, RECURRENCE-ID, STATUS,
SUMMARY, UID) and VTIMEZONE. Other properties and components are not about
when an event starts and are skipped, as RFC 5545 intends. Anything that
would change the dates and is not supported is refused."""
import datetime as dt
import heapq
from itertools import islice

from .errors import ParseError, ValidationError, ZoneError
from .icalinput import _moment
from .parser import parse
from .ruleset import RuleSet
from .validate import dtstart_kind
from .vtimezone import VTimezone, block_changes
from .zones import get_zone, instant

MAX_TEXT = 500_000
MAX_EVENTS = 500
MAX_ZONE_BLOCKS = 100      # STANDARD/DAYLIGHT blocks in the whole file


def content_lines(text):
    """Yield (name, params, value) for every unfolded line."""
    if len(text) > MAX_TEXT:
        raise ParseError(f"calendar is longer than {MAX_TEXT} characters")
    lines = []
    for raw in text.lstrip("\ufeff").split("\n"):
        raw = raw[:-1] if raw.endswith("\r") else raw
        if raw[:1] in (" ", "\t") and lines:
            lines[-1].append(raw[1:])
        elif raw:
            lines.append([raw])
    for number, pieces in enumerate(lines, 1):
        yield _split("".join(pieces), number)


def _split(line, number):
    """NAME;PARAM=a;PARAM="b:c":value, read character by character."""
    parts, current, quoted = [], [], False
    for i, ch in enumerate(line):
        if ch == '"':
            quoted = not quoted
        elif ch == ":" and not quoted:
            parts.append("".join(current))
            value = line[i + 1:]
            break
        elif ch == ";" and not quoted:
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    else:
        raise ParseError(f"line {number} has no ':' separating name and value")
    params = {}
    for item in parts[1:]:
        key, eq, val = item.partition("=")
        if not eq or not key:
            raise ParseError(f"line {number}: parameter must look like NAME=value")
        params[key.upper()] = val
    return parts[0].upper(), params, value


class Component:
    def __init__(self, name):
        self.name, self.lines, self.children = name, [], []

    def all(self, name):
        return [line for line in self.lines if line[0] == name]

    def one(self, name):
        found = self.all(name)
        if len(found) > 1:
            raise ValidationError(f"{self.name} has {name} more than once")
        return found[0] if found else None


def components(text):
    root = Component("FILE")
    stack = [root]
    for name, params, value in content_lines(text):
        if name == "BEGIN":
            if len(stack) > 5:
                raise ParseError("components are nested too deeply")
            child = Component(value.upper())
            stack[-1].children.append(child)
            stack.append(child)
        elif name == "END":
            if len(stack) == 1 or stack[-1].name != value.upper():
                raise ParseError(f"END:{ascii(value)[:30]} does not match a BEGIN")
            stack.pop()
        else:
            stack[-1].lines.append((name, params, value))
    if len(stack) != 1:
        raise ParseError(f"BEGIN:{stack[-1].name} is never closed")
    calendars = [c for c in root.children if c.name == "VCALENDAR"]
    if not calendars:
        raise ParseError("not a calendar file: no BEGIN:VCALENDAR")
    return [child for c in calendars for child in c.children]


def _offset(text):
    sign = {"+": 1, "-": -1}.get(text[:1])
    digits = text[1:]
    if not sign or len(digits) not in (4, 6) or any(c not in "0123456789" for c in digits):
        raise ParseError(f"bad UTC offset {ascii(text)[:20]}")
    hours, minutes, seconds = int(digits[:2]), int(digits[2:4]), int(digits[4:] or 0)
    if hours > 23 or minutes > 59 or seconds > 59:
        raise ParseError(f"bad UTC offset {ascii(text)[:20]}")
    return sign * dt.timedelta(hours=hours, minutes=minutes, seconds=seconds)


def _value(name, item, kind):
    """One date or date-time; errors point into "NAME:value"."""
    return _moment(f"{name}:{item}", name, item, len(name) + 1, kind, None)


def _local(name, value):
    moment = _value(name, value, "DATE-TIME")
    if moment.tzinfo is not None:
        raise ValidationError("times inside VTIMEZONE must be local (no Z)")
    return moment


def _timezone(component):
    tzid = component.one("TZID")
    if not tzid:
        raise ValidationError("VTIMEZONE without TZID")
    changes = []
    for block in component.children:
        if block.name not in ("STANDARD", "DAYLIGHT"):
            continue
        start, frm, to = (block.one(n) for n in ("DTSTART", "TZOFFSETFROM", "TZOFFSETTO"))
        if not (start and frm and to):
            raise ValidationError(
                f"{block.name} needs DTSTART, TZOFFSETFROM and TZOFFSETTO")
        rule = block.one("RRULE")
        extra = [_local("RDATE", v) for _, _, value in block.all("RDATE")
                 for v in value.split(",")]
        changes += block_changes(_local("DTSTART", start[2]), _offset(frm[2]),
                                 _offset(to[2]), rule and rule[2], extra)
    return tzid[2], changes


def _times(line, zones):
    """The values of DTSTART, RDATE, EXDATE or RECURRENCE-ID."""
    name, params, value = line
    kind = params.get("VALUE", "DATE-TIME").upper()
    if kind not in ("DATE", "DATE-TIME"):
        raise ValidationError(f"{name};VALUE={ascii(kind)[:20]} is not supported")
    zone = None
    tzid = params.get("TZID")
    if tzid is not None:
        try:
            zone = get_zone(tzid)          # an IANA name is the better source
        except ZoneError:
            if tzid not in zones:
                raise ZoneError(f"TZID {ascii(tzid)[:60]} is not an IANA name "
                                "and the file has no VTIMEZONE for it") from None
            zone = zones[tzid]
    out = []
    for item in value.split(","):
        moment = _value(name, item, kind)
        if zone is not None:
            if kind == "DATE" or moment.tzinfo is not None:
                raise ValidationError(f"{name}: TZID cannot be combined with Z or a date")
            moment = moment.replace(tzinfo=zone)
        out.append(moment)
    return out


def _single(line, zones):
    values = _times(line, zones)
    if len(values) != 1:
        raise ValidationError(f"{line[0]} takes one value")
    return values[0]


class Series:
    """One event: its repeating pattern plus moved or cancelled occurrences."""

    def __init__(self, uid, summary, ruleset):
        self.uid, self.summary, self.ruleset = uid, summary, ruleset
        self.overrides = {}          # instant of RECURRENCE-ID -> new start or None
        self.cancelled = False
        self.kind = ruleset.kind if ruleset else None

    def __iter__(self):
        if self.cancelled:
            return iter(())
        kept = (x for x in self.ruleset if instant(x) not in self.overrides) \
            if self.ruleset else iter(())
        moved = sorted((x for x in self.overrides.values() if x is not None),
                       key=instant)
        return heapq.merge(kept, iter(moved), key=instant)


def _summary(event):
    line = event.one("SUMMARY")
    text = line[2] if line else "(no title)"
    return text.replace("\\n", " ").replace("\\,", ",").replace("\\;", ";")[:200]


def read_calendar(text):
    """Return a list of Series, one per event (UID), in file order."""
    parts = components(text)
    changes, blocks = {}, 0
    for component in parts:
        if component.name == "VTIMEZONE":
            blocks += len(component.children)
            if blocks > MAX_ZONE_BLOCKS:
                raise ParseError(f"more than {MAX_ZONE_BLOCKS} time zone blocks")
            tzid, found = _timezone(component)
            changes.setdefault(tzid, []).extend(found)
    zones = {name: VTimezone(name, found) for name, found in changes.items()}
    events = [c for c in parts if c.name == "VEVENT"]
    if not events:
        raise ParseError("the calendar has no VEVENT")
    if len(events) > MAX_EVENTS:
        raise ParseError(f"more than {MAX_EVENTS} events")

    series, overrides = {}, []
    for number, event in enumerate(events):
        if event.one("EXRULE"):
            raise ValidationError("EXRULE is not supported (removed from RFC 5545)")
        uid_line = event.one("UID")
        uid = uid_line[2] if uid_line else f"event-{number}"
        if event.one("RECURRENCE-ID"):
            overrides.append((uid, event))
            continue
        if uid in series:
            raise ValidationError(f"two events share the UID {ascii(uid)[:60]}")
        series[uid] = _master(uid, event, zones)

    for uid, event in overrides:
        _override(series, uid, event, zones)
    return list(series.values())


def _master(uid, event, zones):
    start_line = event.one("DTSTART")
    if not start_line:
        raise ValidationError("VEVENT without DTSTART")
    start = _single(start_line, zones)
    rule_line = event.one("RRULE")
    rule = parse(rule_line[2]) if rule_line else None
    rdates = [x for line in event.all("RDATE") for x in _times(line, zones)]
    exdates = [x for line in event.all("EXDATE") for x in _times(line, zones)]
    ruleset = RuleSet(start, rule, rdates=rdates, exdates=exdates,
                      include_dtstart=rule is None)
    if rule is not None:
        next(iter(ruleset), None)          # surface an invalid rule now
    item = Series(uid, _summary(event), ruleset)
    status = event.one("STATUS")
    item.cancelled = bool(status) and status[2].upper() == "CANCELLED"
    return item


def _override(series, uid, event, zones):
    ident = event.one("RECURRENCE-ID")
    if "RANGE" in ident[1]:
        raise ValidationError("RECURRENCE-ID with RANGE=THISANDFUTURE is not supported")
    if event.one("RRULE"):
        raise ValidationError("a moved occurrence may not have its own RRULE")
    original = _single(ident, zones)
    start_line = event.one("DTSTART")
    start = _single(start_line, zones) if start_line else original
    item = series.get(uid)
    if item is None:                      # only the exception was exported
        item = series[uid] = Series(uid, _summary(event), None)
    for value in (original, start):
        found = dtstart_kind(value)
        if item.kind and found != item.kind:
            raise ValidationError("a moved occurrence must use the same kind of "
                                  "time as its event")
        item.kind = found
    if instant(original) in item.overrides:
        raise ValidationError("two changes for the same RECURRENCE-ID")
    status = event.one("STATUS")
    gone = bool(status) and status[2].upper() == "CANCELLED"
    item.overrides[instant(original)] = None if gone else start


def upcoming(text, limit=10):
    """[(summary, [starts...])] for every event in the calendar."""
    return [(s.summary, list(islice(s, limit))) for s in read_calendar(text)]
