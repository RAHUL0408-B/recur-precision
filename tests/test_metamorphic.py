"""Metamorphic laws: see recur/_metamorphic.py."""
import datetime as dt
import pytest
from recur import _metamorphic as m


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_laws_hold_on_random_rules(seed):
    checked, _, bad = m.run(seed, 60)
    assert checked > 30
    assert not bad, bad[:3]


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(10, 16))
def test_laws_hold_on_many_more_rules(seed):
    _, _, bad = m.run(seed, 400)
    assert not bad, bad[:3]


def test_laws_can_fail(monkeypatch):
    """The checker must be able to see a wrong answer (guards against a
    test that can never fail): break the 400-year law on purpose."""
    real = m._shift_years
    monkeypatch.setattr(m, "_shift_years",
                        lambda v, y: real(v, 392 if y == 400 else y))
    _, _, bad = m.run(1, 60, with_why=False)
    assert any(law == "shift400" for law, *_ in bad)


def test_known_rule_obeys_every_law():
    start = dt.datetime(2024, 1, 31, 9, 0)
    assert m.check_one("FREQ=MONTHLY;BYMONTHDAY=31;COUNT=10", start) == []
    assert m.check_why("FREQ=MONTHLY;BYMONTHDAY=31;COUNT=10", start) == []
