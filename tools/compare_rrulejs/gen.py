import json, random, sys, datetime as dt, itertools
from dateutil import rrule as du
from recur import expand, parse, Budget, RecurError
from recur._fuzz import random_rule, random_subdaily_rule, random_start
F = "%Y-%m-%dT%H:%M:%S"
rng = random.Random(int(sys.argv[1])); out = []; skipped = 0
for i in range(int(sys.argv[2])):
    text = random_subdaily_rule(rng) if i % 4 == 3 else random_rule(rng)
    start = random_start(rng)
    try:
        mine = list(itertools.islice(expand(parse(text), start, budget=Budget(60000)), 40))
    except RecurError:
        skipped += 1; continue
    try:
        theirs = [d.strftime(F) for d in itertools.islice(du.rrulestr(text, dtstart=start), 40)]
    except Exception as e:
        theirs = "ERR " + type(e).__name__
    out.append({"rule": text, "start": start.strftime(F),
                "recur": [d.strftime(F) for d in mine], "dateutil": theirs})
json.dump({"cases": out, "skipped": skipped}, open(sys.argv[3], "w"))
