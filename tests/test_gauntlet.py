import pytest
from recur._gauntlet import CASES, run_case


@pytest.mark.parametrize("label,rule,start", CASES, ids=[c[0] for c in CASES])
def test_gauntlet_case_ends_cleanly_and_fast(label, rule, start):
    outcome, seconds = run_case(rule, start)
    assert outcome.startswith(("ok:", "rejected:"))
    assert seconds < 2.0
