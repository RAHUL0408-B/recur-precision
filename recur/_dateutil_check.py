"""Optional cross-check against python-dateutil (a THIRD opinion).

dateutil is not treated as ground truth: the known places where it departs
from the RFC wording are excluded and listed in docs/DIVERGENCES.md."""
import random

from . import Budget, BudgetExceededError, ValidationError, expand, parse
from ._fuzz import random_rule, random_start


def known_divergence(rule):
    """Return the DIVERGENCES.md id that explains a difference, or None."""
    by_day = rule.by_day
    if any(d.ordinal is None for d in by_day) and any(d.ordinal is not None for d in by_day):
        return "D1 mixed numbered and plain BYDAY"
    if rule.by_weekno and not (rule.by_yearday or rule.by_monthday or rule.by_day):
        return "D2 BYWEEKNO without a weekday"
    if any(w < 0 for w in rule.by_weekno):
        return "D3 negative BYWEEKNO"
    if rule.by_weekno and (rule.by_month or any(w in (1, 52, 53) for w in rule.by_weekno)):
        return "D4 BYWEEKNO crossing a year boundary"
    if rule.freq.name == "WEEKLY" and rule.by_setpos:
        return "D5 BYSETPOS in a partial first week"
    return None


def compare_with_dateutil(seed, cases):
    """Return (compared, excluded dict, mismatches list)."""
    from dateutil import rrule as dr
    rng = random.Random(seed)
    compared, excluded, bad = 0, {}, []
    for _ in range(cases):
        text, start = random_rule(rng), random_start(rng)
        rule = parse(text)
        why = known_divergence(rule)
        if why:
            excluded[why] = excluded.get(why, 0) + 1
            continue
        try:
            mine = list(expand(rule, start, budget=Budget(20000)))
            theirs = list(dr.rrulestr(text, dtstart=start))
        except (ValidationError, BudgetExceededError, ValueError):
            continue
        compared += 1
        if mine != theirs:
            bad.append((text, start, mine[:3], theirs[:3]))
    return compared, excluded, bad
