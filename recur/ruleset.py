"""DTSTART + RRULE + RDATE - EXDATE, per RFC 5545 3.8.5.

EXDATE wins over RDATE and RRULE; an instant that appears twice counts once.
DTSTART is NOT added unless it matches the rule or you pass
include_dtstart=True (the RFC calls an unsynchronized DTSTART undefined)."""
import datetime as dt
import heapq

from .budget import Budget
from .engine import expand
from .errors import ValidationError
from .rscale import parse_rule
from .validate import dtstart_kind
from .zones import instant


class RuleSet:
    def __init__(self, dtstart, rule=None, rdates=(), exdates=(),
                 include_dtstart=False, tz=None):
        if tz is not None and isinstance(dtstart, dt.datetime) and dtstart.tzinfo is None:
            dtstart = dtstart.replace(tzinfo=tz)
        self.kind = dtstart_kind(dtstart)
        self.dtstart = dtstart
        self.rule = parse_rule(rule) if isinstance(rule, str) else rule
        self.include_dtstart = include_dtstart
        self.rdates = tuple(self._check(x) for x in rdates)
        self.exdates = frozenset(instant(self._check(x)) for x in exdates)

    def _check(self, value):
        """RDATE/EXDATE values must be of the same kind as DTSTART."""
        k = dtstart_kind(value)
        if k != self.kind:
            raise ValidationError(
                f"RDATE/EXDATE must be the same kind as DTSTART ({self.kind}), got {k}")
        return value

    def __iter__(self):
        streams = []
        if self.rule is not None:
            streams.append(expand(self.rule, self.dtstart, budget=Budget()))
        extra = list(self.rdates)
        if self.include_dtstart:
            extra.append(self.dtstart)
        streams.append(iter(sorted(extra, key=instant)))
        last = None
        for item in heapq.merge(*streams, key=instant):
            key = instant(item)
            if key == last:
                continue          # duplicates count once
            last = key
            if key in self.exdates:
                continue
            yield item

    def first(self, n):
        out = []
        for x in self:
            if len(out) >= n:
                break
            out.append(x)
        return out

    def between(self, after, before, inclusive=True):
        out = []
        for x in self:
            k = instant(x)
            if k > instant(before) or (not inclusive and k == instant(before)):
                break
            if k > instant(after) or (inclusive and k == instant(after)):
                out.append(x)
        return out

    def contains(self, when):
        key = instant(when)
        for x in self:
            k = instant(x)
            if k == key:
                return True
            if k > key:
                return False
        return False
