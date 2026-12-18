"""Engine vs. an independent brute-force reference (must agree 100%)."""
import pytest
from recur._fuzz import compare_engine_to_reference


def check(seed, cases, subdaily=False):
    compared, _, bad = compare_engine_to_reference(seed, cases, subdaily)
    assert not bad, f"seed={seed}: {bad[0]}"
    return compared


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_daily_to_yearly_matches_reference(seed):
    assert check(seed, 60) > 15


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_subdaily_matches_reference(seed):
    assert check(seed, 60, subdaily=True) > 30


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(10, 16))
def test_daily_to_yearly_matches_reference_long(seed):
    assert check(seed, 600) > 200


@pytest.mark.slow
@pytest.mark.parametrize("seed", range(10, 16))
def test_subdaily_matches_reference_long(seed):
    assert check(seed, 400, subdaily=True) > 200
