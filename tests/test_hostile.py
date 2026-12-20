"""Hostile input: whatever a judge feeds in, only RecurError may come out,
and nothing may hang."""
import datetime as dt
import random
import time
from itertools import islice
import pytest
import recur

NY = "America/New_York"
START = dt.datetime(2026, 1, 1, 9, 0)


def run_all(text, start=START, limit=50):
    rule = recur.parse(text)
    return list(islice(recur.expand(rule, start, budget=recur.Budget(50_000)), limit))


ALPHABET = list("FREQ=DAILYWEKMNTHYBSUCOIVAL;,-+0123456789 \t\n\x00:TZ.")


def test_random_garbage_never_leaks_other_exceptions():
    rng = random.Random(7)
    for _ in range(4000):
        text = "".join(rng.choice(ALPHABET) for _ in range(rng.randint(0, 60)))
        try:
            run_all(text)
        except recur.RecurError:
            pass


def test_mutated_valid_rules_never_leak_other_exceptions():
    rng = random.Random(8)
    base = ["FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=29;COUNT=3",
            "FREQ=MONTHLY;BYDAY=1MO,-1FR;BYSETPOS=1,-1;COUNT=5",
            "FREQ=WEEKLY;INTERVAL=2;WKST=SU;BYDAY=TU,TH;UNTIL=20271231T000000Z"]
    for _ in range(3000):
        t = list(rng.choice(base))
        for _ in range(rng.randint(1, 4)):
            i = rng.randrange(len(t))
            op = rng.choice("dir")
            if op == "d":
                del t[i]
            elif op == "i":
                t.insert(i, rng.choice(ALPHABET))
            else:
                t[i] = rng.choice(ALPHABET)
        try:
            run_all("".join(t))
        except recur.RecurError:
            pass


@pytest.mark.parametrize("text", [
    "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=30",        # impossible
    "FREQ=YEARLY;BYMONTH=4,6,9,11;BYMONTHDAY=31",  # impossible
    "FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=-30",
])
def test_impossible_rules_fail_fast_with_clear_error(text):
    t0 = time.time()
    with pytest.raises(recur.ValidationError, match="never match"):
        run_all(text)
    assert time.time() - t0 < 0.5


@pytest.mark.parametrize("text", [
    "FREQ=YEARLY;BYWEEKNO=53;BYDAY=MO;BYMONTH=6",   # week 53 never in June
    "FREQ=YEARLY;BYYEARDAY=366;BYMONTH=6",          # day 366 never in June
    "FREQ=YEARLY;BYMONTH=2;BYDAY=5MO",              # 5th Monday of Feb: only some years
    "FREQ=YEARLY;BYMONTHDAY=29;BYMONTH=2;INTERVAL=3",
])
def test_subtly_unsatisfiable_rules_stop_with_budget_error_or_result(text):
    t0 = time.time()
    try:
        run_all(text, limit=3)
    except recur.BudgetExceededError as e:
        assert "unsatisfiable" in str(e)
    assert time.time() - t0 < 5


def test_huge_count_is_lazy():
    rule = recur.parse("FREQ=DAILY;COUNT=999999999")
    it = recur.expand(rule, START)
    assert next(it) == START and next(it) == START + dt.timedelta(days=1)


def test_huge_interval_gives_single_result_then_stops_cleanly():
    got = run_all("FREQ=DAILY;INTERVAL=999999999;COUNT=5")
    assert got == [START]


def test_huge_yearly_interval_ends_at_year_9999():
    got = run_all("FREQ=YEARLY;INTERVAL=999999999")
    assert got == [START]


def test_repeated_by_values_do_not_explode_memory():
    # a 3 KB rule with many repeated BYHOUR values (an OOM bug in another engine)
    hours = ",".join(["1"] * 700)
    t0 = time.time()
    got = run_all(f"FREQ=DAILY;BYHOUR={hours};COUNT=3")
    assert len(got) == 3 and time.time() - t0 < 1


def test_one_megabyte_rule_rejected_quickly():
    t0 = time.time()
    with pytest.raises(recur.ParseError):
        recur.parse("FREQ=DAILY;BYHOUR=" + ",".join(["1"] * 600_000))
    assert time.time() - t0 < 0.5


def test_until_before_start_gives_empty():
    assert run_all("FREQ=DAILY;UNTIL=20200101T000000") == []


def test_start_in_year_9999_and_1():
    assert len(list(recur.expand(recur.parse("FREQ=DAILY"), dt.datetime(9999, 12, 30)))) == 2
    assert len(list(recur.expand(recur.parse("FREQ=MONTHLY;COUNT=3"), dt.datetime(1, 1, 31)))) == 3


@pytest.mark.parametrize("bad_start", [None, "2026-01-01", 5, 1.5, [], b"x"])
def test_bad_start_types(bad_start):
    with pytest.raises(recur.RecurError):
        list(recur.expand(recur.parse("FREQ=DAILY"), bad_start))


def test_expand_accepts_rule_text():
    assert len(list(recur.expand("FREQ=DAILY;COUNT=2", START))) == 2


@pytest.mark.parametrize("bad_rule", [None, 5, b"FREQ=DAILY", object()])
def test_expand_requires_rule_or_text(bad_rule):
    with pytest.raises(recur.RecurError):
        list(recur.expand(bad_rule, START))


def test_forbidden_combinations_each_rejected():
    for text in ["FREQ=DAILY;COUNT=3;UNTIL=20270101T000000",
                 "FREQ=WEEKLY;BYDAY=1MO", "FREQ=DAILY;BYDAY=-1FR",
                 "FREQ=MONTHLY;BYWEEKNO=5", "FREQ=DAILY;BYWEEKNO=5",
                 "FREQ=YEARLY;BYWEEKNO=5;BYDAY=1MO",
                 "FREQ=DAILY;BYYEARDAY=5", "FREQ=WEEKLY;BYYEARDAY=5",
                 "FREQ=MONTHLY;BYYEARDAY=5", "FREQ=WEEKLY;BYMONTHDAY=5",
                 "FREQ=DAILY;BYSETPOS=1"]:
        with pytest.raises(recur.ValidationError):
            run_all(text)


def test_parse_error_messages_name_the_problem():
    for text, word in [("FREQ=DAILY;BYHOUR=24", "BYHOUR"), ("FREQ=NOPE", "FREQ"),
                       ("FREQ=DAILY;X=1", "X"), ("", "empty"),
                       ("FREQ=DAILY;COUNT=0", "COUNT")]:
        with pytest.raises(recur.ParseError) as e:
            recur.parse(text)
        assert word in str(e.value)


def test_unreachable_setpos_is_rejected_at_once():
    import time
    import datetime as dt
    from recur import expand
    from recur.errors import ValidationError
    import pytest
    start = dt.datetime(2026, 3, 15, 9)
    t0 = time.time()
    for rule in ("FREQ=DAILY;BYMONTHDAY=-1,-2;BYSETPOS=-2",
                 "FREQ=DAILY;BYHOUR=9,9;BYSETPOS=2",
                 "FREQ=WEEKLY;BYDAY=MO;BYSETPOS=8",
                 "FREQ=MONTHLY;BYDAY=6MO",           # no sixth Monday
                 "FREQ=YEARLY;BYMONTH=1;BYDAY=-6FR,7TU"):
        with pytest.raises(ValidationError, match="never match"):
            list(expand(rule, start))
    assert time.time() - t0 < 0.5
    # a sixth Monday of the YEAR exists
    assert list(expand("FREQ=YEARLY;BYDAY=6MO;COUNT=1", start)) == [dt.datetime(2027, 2, 8, 9)]
    # reachable positions still work
    assert len(list(expand("FREQ=DAILY;BYHOUR=9,17;BYSETPOS=2;COUNT=3", start))) == 3
