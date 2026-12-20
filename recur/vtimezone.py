"""A time zone defined inside a calendar file (RFC 5545 3.6.5 VTIMEZONE).

Used only when a TZID is not an IANA name (Outlook writes names such as
"Eastern Standard Time"). Each STANDARD or DAYLIGHT block says: from this
local time on, the offset changes from TZOFFSETFROM to TZOFFSETTO, and an
RRULE may repeat that every year."""
import bisect
import dataclasses
import datetime as dt

from .budget import Budget
from .engine import expand
from .errors import ValidationError
from .model import Freq
from .parser import parse

MAX_CHANGES = 2000     # per block; 1000 years of two changes a year
LAST_YEAR = 2200       # repeating changes are not expanded beyond this


def block_changes(start, offset_from, offset_to, rule_text=None, rdates=()):
    """The (utc_instant, offset_from, offset_to) changes of one block."""
    onsets = [start, *rdates]
    if rule_text:
        rule = parse(rule_text)
        if rule.freq is not Freq.YEARLY:
            raise ValidationError("a VTIMEZONE rule must be FREQ=YEARLY")
        if rule.until is not None and rule.until_is_utc:
            local = rule.until + offset_from        # compare in local time
            rule = dataclasses.replace(rule, until=local, until_is_utc=False)
        for count, onset in enumerate(expand(rule, start, budget=Budget(100_000))):
            if onset.year > LAST_YEAR or count >= MAX_CHANGES:
                break
            onsets.append(onset)
    try:
        return [(onset - offset_from, offset_from, offset_to) for onset in onsets]
    except OverflowError:
        raise ValidationError("VTIMEZONE change is outside years 1 to 9999") from None


class VTimezone(dt.tzinfo):
    def __init__(self, name, changes):
        if not changes:
            raise ValidationError("VTIMEZONE needs a STANDARD or DAYLIGHT block")
        self.name = name
        self.changes = sorted(set(changes))
        self._utc = [c[0] for c in self.changes]
        # local time at which each change begins to matter (gap or overlap)
        self._edge = [u + min(a, b) for u, a, b in self.changes]

    def utcoffset(self, value):
        if value is None:
            return None
        naive = value.replace(tzinfo=None)
        i = bisect.bisect_right(self._edge, naive) - 1
        if i < 0:
            return self.changes[0][1]
        utc, before, after = self.changes[i]
        if naive - utc < max(before, after):     # skipped or repeated time
            return before if value.fold == 0 else after
        return after

    def fromutc(self, value):
        utc = value.replace(tzinfo=None)
        i = bisect.bisect_right(self._utc, utc) - 1
        if i < 0:
            return (utc + self.changes[0][1]).replace(tzinfo=self)
        at, before, after = self.changes[i]
        fold = 1 if after < before and utc - at < before - after else 0
        return (utc + after).replace(tzinfo=self, fold=fold)

    def dst(self, value):
        return None

    def tzname(self, value):
        return self.name

    def __repr__(self):
        return f"VTimezone({ascii(self.name)})"
