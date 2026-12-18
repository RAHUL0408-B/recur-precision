import io
import pytest
from recur.cli import main


def run(*argv):
    out = io.StringIO()
    code = main(list(argv), out)
    return code, out.getvalue()


def test_bare_rule_means_next():
    code, text = run("FREQ=DAILY;COUNT=2", "--start", "2026-01-01T09:00")
    assert code == 0 and "2026-01-01 09:00:00" in text and "2026-01-02" in text


def test_tz_and_json():
    code, text = run("next", "FREQ=DAILY;COUNT=1", "--start", "2026-01-01T09:00",
                     "--tz", "Asia/Kolkata", "--json")
    assert code == 0 and "+05:30" in text and text.strip().startswith("[")


def test_explain_and_why_commands():
    assert "Every 2 weeks" in run("explain", "FREQ=WEEKLY;INTERVAL=2")[1]
    code, text = run("why", "FREQ=MONTHLY;BYDAY=-1FR", "2026-02-20", "--start", "2026-01-01T09:00")
    assert code == 0 and text.startswith("NO")


@pytest.mark.parametrize("argv,code", [
    (["FREQ=DAILY;BYHOUR=25"], 2),
    (["FREQ=YEARLY;BYMONTH=2;BYMONTHDAY=30"], 2),
    (["FREQ=DAILY", "--start", "not-a-date"], 2),
    (["FREQ=DAILY", "--tz", "Mars/Phobos", "--start", "2026-01-01T09:00"], 2),
    (["FREQ=SECONDLY;BYMONTH=6", "--start", "2026-01-01T00:00"], 3),
])
def test_errors_exit_nonzero_without_traceback(argv, code, capsys):
    got, _ = run(*argv)
    assert got == code
    assert capsys.readouterr().err.startswith("error:")


def test_no_command_prints_help():
    code, text = run()
    assert code == 0 and "selfcheck" in text


def test_gauntlet_command():
    code, text = run("gauntlet")
    assert code == 0 and "30 February" in text


def test_selfcheck_command_passes():
    code, text = run("selfcheck", "--cases", "40")
    assert code == 0 and "ALL CHECKS PASSED" in text
