"""Daylight saving checked against a second, separately written resolution of
local times (recur/_fuzz.py)."""
import datetime as dt
from zoneinfo import ZoneInfo

import pytest

from recur import _fuzz


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_engine_matches_reference_in_time_zones(seed):
    compared, _, bad = _fuzz.compare_zoned_to_reference(seed, 80)
    assert compared > 40
    assert not bad, bad[:3]


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(20, 28))
def test_many_more_zoned_rules(seed):
    _, _, bad = _fuzz.compare_zoned_to_reference(seed, 400)
    assert not bad, bad[:3]


def test_the_second_resolver_on_known_clock_changes():
    zone = ZoneInfo("America/New_York")
    gap = _fuzz._own_resolve(dt.datetime(2026, 3, 8, 2, 30), zone)
    twice = _fuzz._own_resolve(dt.datetime(2026, 11, 1, 1, 30), zone)
    assert gap == dt.datetime(2026, 3, 8, 7, 30)       # 03:30 EDT
    assert twice == dt.datetime(2026, 11, 1, 5, 30)    # first 01:30, EDT
