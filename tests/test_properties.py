"""Invariants that must hold for ANY rule, in the nastiest zones we know."""
import datetime as dt
import random
from itertools import islice
from zoneinfo import ZoneInfo
import pytest
import recur
from recur._fuzz import random_rule, random_subdaily_rule
from recur.zones import resolve_local

UTC = dt.timezone.utc
ZONES = ["America/New_York", "Europe/London", "Europe/Dublin",   # Dublin: negative DST
         "Australia/Lord_Howe", "Pacific/Chatham", "Pacific/Apia",
         "Africa/Casablanca", "America/Sao_Paulo", "Asia/Tehran",
         "Asia/Kolkata", "Pacific/Kiritimati", "America/St_Johns"]


def start_near_transition(rng):
    return dt.datetime(rng.randint(2005, 2027), rng.randint(1, 12), rng.randint(1, 28),
                       rng.choice([0, 1, 2, 3, 12, 23]), rng.choice([0, 15, 30, 45]), 0)


def cases(seed, n):
    rng = random.Random(seed)
    for _ in range(n):
        text = random_subdaily_rule(rng) if rng.random() < .3 else random_rule(rng)
        zone = ZoneInfo(rng.choice(ZONES))
        yield text, start_near_transition(rng).replace(tzinfo=zone)


def expand_or_none(text, start):
    try:
        rule = recur.parse(text)
        return rule, list(islice(recur.expand(rule, start, budget=recur.Budget(30000)), 60))
    except (recur.ValidationError, recur.BudgetExceededError):
        return None, None


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_instants_strictly_increase_and_respect_count(seed):
    checked = 0
    for text, start in cases(seed, 120):
        rule, got = expand_or_none(text, start)
        if got is None:
            continue
        checked += 1
        instants = [g.astimezone(UTC) for g in got]
        assert instants == sorted(set(instants)), (text, start)
        if rule.count is not None:
            assert len(got) <= rule.count, (text, start)
        first = resolve_local(start.replace(tzinfo=None), start.tzinfo)
        assert all(i >= first.astimezone(UTC) for i in instants), (text, start)
    assert checked > 50


@pytest.mark.parametrize("seed", [5, 6])
def test_until_is_never_exceeded(seed):
    rng = random.Random(seed)
    for text, start in cases(seed, 80):
        until = (start.astimezone(UTC) + dt.timedelta(days=rng.randint(1, 400)))
        text = text.rsplit(";COUNT=", 1)[0] + ";UNTIL=" + until.strftime("%Y%m%dT%H%M%SZ")
        rule, got = expand_or_none(text, start)
        if got is None:
            continue
        assert all(g.astimezone(UTC) <= until for g in got), (text, start)


@pytest.mark.parametrize("seed", [7, 8])
def test_daily_series_keeps_wall_clock_except_inside_a_gap(seed):
    """No cumulative drift: every date is rebuilt from DTSTART's wall clock."""
    rng = random.Random(seed)
    for _ in range(60):
        zone = ZoneInfo(rng.choice(ZONES))
        start = start_near_transition(rng).replace(tzinfo=zone)
        got = list(recur.expand("FREQ=DAILY;COUNT=400", start))
        wall = start.replace(tzinfo=None).time()
        for g in got:
            naive = g.replace(tzinfo=None)
            if naive.time() != wall:
                # allowed only when that wall time does not exist that day
                wanted = dt.datetime.combine(naive.date(), wall)
                assert resolve_local(wanted, zone).replace(tzinfo=None) != wanted or \
                    naive.date() != wanted.date(), (zone, start, g)


@pytest.mark.parametrize("seed", [9, 10])
def test_text_round_trip_gives_same_series(seed):
    rng = random.Random(seed)
    for _ in range(150):
        text = random_subdaily_rule(rng) if rng.random() < .3 else random_rule(rng)
        rule = recur.parse(text)
        again = recur.parse(rule.to_text())
        assert again == rule, text
        assert again.to_text() == rule.to_text()


def test_nothing_but_recur_errors_in_nasty_zones():
    for text, start in cases(11, 300):
        try:
            list(islice(recur.expand(text, start, budget=recur.Budget(20000)), 30))
        except recur.RecurError:
            pass
