"""Engine vs. an independent brute-force reference (must agree 100%)."""
import random
import pytest
import recur
import sys, os; sys.path.insert(0, os.path.dirname(__file__))
from reference import reference_expand
from gen import random_rule, random_start

WD = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


def reference_for(rule, start):
    return reference_expand(
        rule.freq.name, start, interval=rule.interval, count=rule.count,
        until=rule.until, bymonth=rule.by_month, byweekno=rule.by_weekno,
        byyearday=rule.by_yearday, bymonthday=rule.by_monthday,
        byday=[(d.ordinal, d.weekday) for d in rule.by_day],
        byhour=rule.by_hour, byminute=rule.by_minute, bysecond=rule.by_second,
        bysetpos=rule.by_setpos, wkst=rule.wkst, limit_days=366 * 60)


def run(seed, n):
    rng = random.Random(seed)
    compared = 0
    for _ in range(n):
        text, start = random_rule(rng), random_start(rng)
        rule = recur.parse(text)
        try:
            mine = list(recur.expand(rule, start, budget=recur.Budget(60000)))
        except recur.ValidationError:
            continue  # strictly rejected combination, covered in test_validate
        except recur.BudgetExceededError:
            continue  # unsatisfiable rule; covered in test_budget
        ref = reference_for(rule, start)
        horizon = start.replace(year=start.year + 55)  # reference looks 60y
        mine = [m for m in mine if m < horizon]
        ref = [r for r in ref if r < horizon]
        assert mine == ref, (f"seed={seed} rule={text} start={start}\n"
                             f" mine={mine[:5]}\n ref ={ref[:5]}")
        compared += 1
    return compared


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_engine_matches_reference(seed):
    assert run(seed, 60) > 15


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(10, 16))
def test_engine_matches_reference_long(seed):
    assert run(seed, 600) > 200
