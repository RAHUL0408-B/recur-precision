"""Seeded random rule generators and the engine-vs-reference comparison."""
import datetime as dt

WD = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


def random_rule(rng, allow_weekno=True):
    f = rng.choice(["DAILY", "WEEKLY", "MONTHLY", "YEARLY"])
    p = [f"FREQ={f}"]
    if rng.random() < .4:
        p.append(f"INTERVAL={rng.randint(1, 4)}")
    if rng.random() < .3:
        p.append("WKST=" + rng.choice(WD))
    if f in ("DAILY", "MONTHLY", "YEARLY") and rng.random() < .4:
        p.append("BYMONTH=" + ",".join(map(str, sorted(
            rng.sample(range(1, 13), rng.randint(1, 3))))))
    has_weekno = False
    if allow_weekno and f == "YEARLY" and rng.random() < .2:
        has_weekno = True
        p.append("BYWEEKNO=" + ",".join(str(rng.choice(
            [1, 10, 20, 52, 53, -1, -2])) for _ in range(rng.randint(1, 2))))
    if f == "YEARLY" and rng.random() < .15:
        p.append("BYYEARDAY=" + ",".join(str(rng.choice(
            [1, 60, 100, 200, 366, -1, -100])) for _ in range(2)))
    if f in ("MONTHLY", "YEARLY", "DAILY") and rng.random() < .35:
        p.append("BYMONTHDAY=" + ",".join(str(rng.choice(
            [1, 2, 15, 29, 30, 31, -1, -2])) for _ in range(rng.randint(1, 2))))
    if rng.random() < .45:
        items = []
        for _ in range(rng.randint(1, 3)):
            o = ""
            if f in ("MONTHLY", "YEARLY") and not has_weekno and rng.random() < .5:
                o = str(rng.choice([1, 2, 3, -1, -2]))
            items.append(o + rng.choice(WD))
        p.append("BYDAY=" + ",".join(items))
    if rng.random() < .2:
        p.append("BYHOUR=" + ",".join(map(str, rng.sample(range(0, 24), 2))))
    if rng.random() < .2 and len(p) > 1:
        p.append("BYSETPOS=" + ",".join(str(rng.choice([1, 2, -1, -2]))
                                       for _ in range(rng.randint(1, 2))))
    p.append(f"COUNT={rng.randint(1, 25)}")
    return ";".join(p)


def random_start(rng):
    return dt.datetime(rng.randint(1996, 2030), rng.randint(1, 12),
                       rng.randint(1, 28), rng.randint(0, 23),
                       rng.choice([0, 30]), 0)


def random_subdaily_rule(rng):
    f = rng.choice(["HOURLY", "MINUTELY", "SECONDLY"])
    p = [f"FREQ={f}", f"INTERVAL={rng.randint(1, 7)}"]
    if rng.random() < .3:
        p.append("BYMONTH=" + str(rng.randint(1, 12)))
    if rng.random() < .3:
        p.append("BYDAY=" + ",".join(rng.sample(WD, rng.randint(1, 4))))
    if rng.random() < .4:
        p.append("BYHOUR=" + ",".join(map(str, sorted(rng.sample(range(24), 3)))))
    if f != "HOURLY" and rng.random() < .3:
        p.append("BYMINUTE=" + ",".join(map(str, sorted(rng.sample(range(60), 4)))))
    elif f == "HOURLY" and rng.random() < .5:
        p.append("BYMINUTE=" + ",".join(map(str, sorted(rng.sample(range(60), 3)))))
    if f != "SECONDLY" and rng.random() < .3:
        p.append("BYSECOND=" + ",".join(map(str, sorted(rng.sample(range(60), 3)))))
    elif f == "SECONDLY" and rng.random() < .5:
        p.append("BYSECOND=" + ",".join(map(str, sorted(rng.sample(range(60), 20)))))
    if rng.random() < .15 and len(p) > 2:
        p.append("BYSETPOS=" + rng.choice(["1", "-1", "2"]))
    p.append(f"COUNT={rng.randint(1, 30)}")
    return ";".join(p)


def compare_engine_to_reference(seed, cases, subdaily=False):
    """Return (compared, mismatches). Rules the validator rejects, or that
    exceed the work budget, are skipped and counted separately."""
    import random
    from . import Budget, BudgetExceededError, ValidationError, expand, parse
    from ._reference import reference_expand, reference_subdaily
    rng = random.Random(seed)
    compared, skipped, bad = 0, 0, []
    for _ in range(cases):
        text = random_subdaily_rule(rng) if subdaily else random_rule(rng)
        start = random_start(rng)
        rule = parse(text)
        try:
            mine = list(expand(rule, start, budget=Budget(60000)))
        except (ValidationError, BudgetExceededError):
            skipped += 1
            continue
        kw = dict(interval=rule.interval, count=rule.count, until=rule.until,
                  bymonth=rule.by_month, byyearday=rule.by_yearday,
                  bymonthday=rule.by_monthday,
                  byday=[(d.ordinal, d.weekday) for d in rule.by_day],
                  byhour=rule.by_hour, byminute=rule.by_minute,
                  bysecond=rule.by_second, bysetpos=rule.by_setpos, wkst=rule.wkst)
        if subdaily:
            ref = reference_subdaily(rule.freq.name, start, **kw)
        else:
            ref = reference_expand(rule.freq.name, start, byweekno=rule.by_weekno,
                                   limit_days=366 * 60, **kw)
            horizon = start.replace(year=start.year + 55)  # reference looks 60y
            mine = [m for m in mine if m < horizon]
            ref = [r for r in ref if r < horizon]
        compared += 1
        if mine != ref:
            bad.append((text, start, mine[:4], ref[:4]))
    return compared, skipped, bad


ZONES = ["America/New_York", "Europe/London", "Europe/Dublin", "America/Havana",
         "America/Santiago", "Australia/Lord_Howe", "Antarctica/Troll",
         "Africa/Casablanca", "Asia/Kolkata", "Pacific/Apia"]


def _own_resolve(naive, zone):
    """RFC 5545 3.3.5 written a second way, without recur.zones: try the
    offsets in force a day before and a day after, keep those that convert
    back to the same wall time, take the earliest; in a gap use the offset
    from before it. Returns the instant as naive UTC."""
    day = dt.timedelta(days=1)
    offsets = [(naive + shift).replace(tzinfo=zone).utcoffset() for shift in (-day, day)]
    real = []
    for off in offsets:
        utc = (naive - off).replace(tzinfo=dt.timezone.utc)
        if utc.astimezone(zone).replace(tzinfo=None) == naive:
            real.append(naive - off)
    return min(real) if real else naive - offsets[0]


def compare_zoned_to_reference(seed, cases):
    """DAILY..YEARLY in time zones, near the hours where clocks change.
    Return (compared, skipped, mismatches) like compare_engine_to_reference."""
    import dataclasses
    import random
    from itertools import islice
    from zoneinfo import ZoneInfo
    from . import Budget, RecurError, expand, parse
    from ._reference import reference_expand
    rng = random.Random(seed)
    compared, skipped, bad = 0, 0, []
    for _ in range(cases):
        text = random_rule(rng)
        zone = ZoneInfo(rng.choice(ZONES))
        start = random_start(rng).replace(hour=rng.randint(0, 3))
        rule = dataclasses.replace(parse(text), count=None)
        try:
            mine = list(islice(expand(rule, start.replace(tzinfo=zone),
                                      budget=Budget(60000)), 30))
        except RecurError:
            skipped += 1
            continue
        ref = reference_expand(
            rule.freq.name, start, interval=rule.interval, count=40,
            bymonth=rule.by_month, byweekno=rule.by_weekno,
            byyearday=rule.by_yearday, bymonthday=rule.by_monthday,
            byday=[(d.ordinal, d.weekday) for d in rule.by_day],
            byhour=rule.by_hour, byminute=rule.by_minute,
            bysecond=rule.by_second, bysetpos=rule.by_setpos, wkst=rule.wkst,
            limit_days=366 * 60)
        want = []
        for naive in ref:
            moment = _own_resolve(naive, zone)
            if not want or moment > want[-1]:    # one instant counts once
                want.append(moment)
        got = [m.astimezone(dt.timezone.utc).replace(tzinfo=None) for m in mine]
        horizon = start.replace(year=start.year + 55)
        got = [g for g in got if g < horizon]
        want = [w for w in want if w < horizon][:30]
        compared += 1
        if got != want:
            bad.append((text, f"{start} {zone.key}", got[:4], want[:4]))
    return compared, skipped, bad
