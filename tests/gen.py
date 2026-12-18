"""Seeded random rule generator shared by the differential tests."""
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
