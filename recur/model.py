"""Immutable data model for a parsed recurrence rule."""
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple, Union
import datetime as _dt


class Freq(Enum):
    SECONDLY = 1
    MINUTELY = 2
    HOURLY = 3
    DAILY = 4
    WEEKLY = 5
    MONTHLY = 6
    YEARLY = 7


# Monday=0 .. Sunday=6, matching datetime.weekday().
WEEKDAY_CODES = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")


@dataclass(frozen=True)
class WeekdayNum:
    weekday: int                  # 0=MO .. 6=SU
    ordinal: Optional[int] = None  # +-1..53 or None

    def to_text(self):
        prefix = "" if self.ordinal is None else str(self.ordinal)
        return prefix + WEEKDAY_CODES[self.weekday]


@dataclass(frozen=True)
class Rule:
    freq: Freq
    interval: int = 1
    count: Optional[int] = None
    until: Optional[Union[_dt.date, _dt.datetime]] = None
    until_is_utc: bool = False
    by_second: Tuple[int, ...] = ()
    by_minute: Tuple[int, ...] = ()
    by_hour: Tuple[int, ...] = ()
    by_day: Tuple[WeekdayNum, ...] = ()
    by_monthday: Tuple[int, ...] = ()
    by_yearday: Tuple[int, ...] = ()
    by_weekno: Tuple[int, ...] = ()
    by_month: Tuple[int, ...] = ()
    by_setpos: Tuple[int, ...] = ()
    wkst: int = 0  # Monday by default (RFC 5545)

    def to_text(self):
        parts = [f"FREQ={self.freq.name}"]
        if self.interval != 1:
            parts.append(f"INTERVAL={self.interval}")
        if self.count is not None:
            parts.append(f"COUNT={self.count}")
        if self.until is not None:
            if isinstance(self.until, _dt.datetime):
                z = "Z" if self.until_is_utc else ""
                parts.append("UNTIL=" + self.until.strftime("%Y%m%dT%H%M%S") + z)
            else:
                parts.append("UNTIL=" + self.until.strftime("%Y%m%d"))

        def nums(name, values):
            if values:
                parts.append(name + "=" + ",".join(str(v) for v in values))

        nums("BYMONTH", self.by_month)
        nums("BYWEEKNO", self.by_weekno)
        nums("BYYEARDAY", self.by_yearday)
        nums("BYMONTHDAY", self.by_monthday)
        if self.by_day:
            parts.append("BYDAY=" + ",".join(d.to_text() for d in self.by_day))
        nums("BYHOUR", self.by_hour)
        nums("BYMINUTE", self.by_minute)
        nums("BYSECOND", self.by_second)
        nums("BYSETPOS", self.by_setpos)
        if self.wkst != 0:
            parts.append("WKST=" + WEEKDAY_CODES[self.wkst])
        return ";".join(parts)
