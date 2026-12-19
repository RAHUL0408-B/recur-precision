"""The browser demo fetches a hand-written list of modules. A module missing
from that list breaks the live page while every other test stays green."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_demo_loads_every_module():
    html = (ROOT / "docs" / "demo.html").read_text(encoding="utf-8")
    block = re.search(r"const FILES = \[(.*?)\];", html, re.S).group(1)
    listed = set(re.findall(r'"(\w+)"', block))
    modules = {p.stem for p in (ROOT / "recur").glob("*.py")} - {"__main__"}
    assert listed == modules
