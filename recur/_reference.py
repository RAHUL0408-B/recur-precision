"""Independent brute-force reference oracle (used by tests and `selfcheck`).

Deliberately shares NO code with recur/: it walks every calendar day from
the period start and tests each day literally against the RFC 5545 wording,
using the `calendar` module and plain arithmetic. Slow but obviously
correct. Floating (naive) datetimes only; DST is tested separately.
"""
import calendar
import datetime as dt

WD = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


def _week_of(day, wkst):
    """(week-year, week-number, weeks-in-that-year); week 1 has >= 4 days."""
    def start(y):
        d = dt.date(y, 1, 1)
        while True:
            # walk back to the week start, then decide which side is week 1
            back = d
            while back.weekday() != wkst:
                back -= dt.timedelta(days=1)
            days_in_new_year = sum(1 for i in range(7)
                                   if (back + dt.timedelta(days=i)).year == y)
            return back if days_in_new_year >= 4 else back + dt.timedelta(days=7)
    for y in (day.year + 1, day.year, day.year - 1):
        if y >= 1 and y + 1 <= 9999 and day >= start(y):
            return y, (day - start(y)).days // 7 + 1, (start(y + 1) - start(y)).days // 7
    return day.year, 1, 52


def _matches_day(rule, day, start, freq):
    p = rule
    wk = p["wkst"]
    by_month = p["bymonth"]
    by_monthday = p["bymonthday"]
    by_yearday = p["byyearday"]
    by_weekno = p["byweekno"]
    by_day = p["byday"]
    if freq == "YEARLY":
        spec = by_weekno or by_yearday or by_monthday or by_day
        if not spec:
            by_monthday = [start.day]
            by_month = by_month or [start.month]
        elif by_weekno and not (by_yearday or by_monthday or by_day):
            by_day = [(None, start.weekday())]
    elif freq == "MONTHLY" and not (by_monthday or by_day):
        by_monthday = [start.day]
    elif freq == "WEEKLY" and not by_day:
        by_day = [(None, start.weekday())]
    if by_month and day.month not in by_month:
        return False
    if by_weekno:
        _, n, tot = _week_of(day, wk)
        if n not in by_weekno and n - tot - 1 not in by_weekno:
            return False
    if by_yearday:
        yd = (day - dt.date(day.year, 1, 1)).days + 1
        ylen = 366 if calendar.isleap(day.year) else 365
        if yd not in by_yearday and yd - ylen - 1 not in by_yearday:
            return False
    if by_monthday:
        dim = calendar.monthrange(day.year, day.month)[1]
        if day.day not in by_monthday and day.day - dim - 1 not in by_monthday:
            return False
    if by_day:
        ok = False
        for ordinal, wd in by_day:
            if wd != day.weekday():
                continue
            if ordinal is None:
                ok = True
                break
            in_month = freq == "MONTHLY" or (freq == "YEARLY" and by_month)
            if in_month:
                same = [d for d in range(1, calendar.monthrange(day.year, day.month)[1] + 1)
                        if dt.date(day.year, day.month, d).weekday() == wd]
                idx = same.index(day.day)
            else:
                first = dt.date(day.year, 1, 1)
                same = []
                d = first
                while d.year == day.year:
                    if d.weekday() == wd:
                        same.append(d)
                    d += dt.timedelta(days=1)
                idx = same.index(day)
            if ordinal == idx + 1 or ordinal == idx - len(same):
                ok = True
                break
        if not ok:
            return False
    return True


def reference_expand(freq, start, interval=1, count=None, until=None,
                     bymonth=(), byweekno=(), byyearday=(), bymonthday=(),
                     byday=(), byhour=(), byminute=(), bysecond=(),
                     bysetpos=(), wkst=0, limit_days=366 * 400):
    """byday items are (ordinal or None, weekday-int)."""
    rule = dict(bymonth=list(bymonth), byweekno=list(byweekno),
                byyearday=list(byyearday), bymonthday=list(bymonthday),
                byday=list(byday), wkst=wkst)
    times = sorted({dt.time(h, m, s)
                    for h in (byhour or [start.hour])
                    for m in (byminute or [start.minute])
                    for s in {min(x, 59) for x in (bysecond or [start.second])}})
    out = []
    sd = start.date()
    # group days into periods by a period-id function, walk day by day
    def period_id(d):
        if freq == "DAILY":
            return (d - sd).days
        if freq == "WEEKLY":
            s0 = sd - dt.timedelta(days=(sd.weekday() - wkst) % 7)
            return (d - s0).days // 7
        if freq == "MONTHLY":
            return (d.year * 12 + d.month) - (sd.year * 12 + sd.month)
        return d.year - sd.year
    # start from the first day of start's period
    if freq == "YEARLY":
        day = dt.date(sd.year, 1, 1)
    elif freq == "MONTHLY":
        day = dt.date(sd.year, sd.month, 1)
    elif freq == "WEEKLY":
        day = sd - dt.timedelta(days=(sd.weekday() - wkst) % 7)
    else:
        day = sd
    current, bucket, steps = None, [], 0

    def flush(bucket):
        cands = [dt.datetime.combine(d, t) for d in bucket for t in times]
        if bysetpos:
            chosen = set()
            for p in bysetpos:
                i = p - 1 if p > 0 else len(cands) + p
                if 0 <= i < len(cands):
                    chosen.add(cands[i])
            cands = sorted(chosen)
        return cands

    while steps < limit_days:
        pid = period_id(day)
        if current is None:
            current = pid
        if pid != current:
            if current % interval == 0:
                for c in flush(bucket):
                    if c < start:
                        continue
                    if until is not None and c > until:
                        return out
                    out.append(c)
                    if count is not None and len(out) >= count:
                        return out
            bucket, current = [], pid
        if pid % interval == 0 and _matches_day(rule, day, start, freq):
            bucket.append(day)
        try:
            day += dt.timedelta(days=1)
        except OverflowError:
            break
        steps += 1
    return out


def reference_subdaily(freq, start, interval=1, count=None, until=None,
                       bymonth=(), byyearday=(), bymonthday=(), byday=(),
                       byhour=(), byminute=(), bysecond=(), bysetpos=(),
                       wkst=0, limit_steps=200_000):
    """Floating HOURLY/MINUTELY/SECONDLY: look at every step, keep those
    that pass the limits, expand the shorter parts inside each step."""
    rule = dict(bymonth=list(bymonth), byweekno=[], byyearday=list(byyearday),
                bymonthday=list(bymonthday), byday=list(byday), wkst=wkst)
    unit = {"HOURLY": 3600, "MINUTELY": 60, "SECONDLY": 1}[freq]
    step = dt.timedelta(seconds=unit * interval)
    out = []
    secs = sorted({min(x, 59) for x in bysecond})
    for k in range(limit_steps):
        base = start + step * k
        if not _matches_day(rule, base.date(), start, freq):
            continue
        if byhour and base.hour not in byhour:
            continue
        if freq != "HOURLY" and byminute and base.minute not in byminute:
            continue
        if freq == "SECONDLY":
            if secs and min(base.second, 59) not in secs:
                continue
            cands = [base]
        elif freq == "MINUTELY":
            cands = [base.replace(second=x) for x in (secs or [base.second])]
        else:
            cands = [base.replace(minute=m, second=x)
                     for m in (sorted(byminute) or [base.minute])
                     for x in (secs or [base.second])]
        if bysetpos:
            chosen = set()
            for p in bysetpos:
                i = p - 1 if p > 0 else len(cands) + p
                if 0 <= i < len(cands):
                    chosen.add(i)
            cands = [cands[i] for i in sorted(chosen)]
        for c in cands:
            if c < start:
                continue
            if until is not None and c > until:
                return out
            out.append(c)
            if count is not None and len(out) >= count:
                return out
    return out
