"""Risk B7: no keys or tokens in the repository, and no stray junk."""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "scratch", "__pycache__", ".pytest_cache", "node_modules"}
SECRET_PATTERNS = {
    "GitHub token": r"gh[pousr]_[A-Za-z0-9]{30,}",
    "GitHub fine-grained token": r"github_pat_[A-Za-z0-9_]{30,}",
    "AWS access key": r"AKIA[0-9A-Z]{16}",
    "Google API key": r"AIza[0-9A-Za-z_\-]{35}",
    "Slack token": r"xox[abprs]-[A-Za-z0-9-]{10,}",
    "Anthropic/OpenAI style key": r"sk-[A-Za-z0-9_\-]{32,}",
    "private key block": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
}


def _files():
    for path in ROOT.rglob("*"):
        if path.is_file() and not (set(path.relative_to(ROOT).parts) & SKIP_DIRS):
            yield path


def test_no_secret_patterns_in_any_file():
    hits = []
    for path in _files():
        if path.stat().st_size > 2_000_000:
            continue
        text = path.read_bytes().decode("utf-8", "ignore")
        for name, pattern in SECRET_PATTERNS.items():
            if re.search(pattern, text):
                hits.append((str(path.relative_to(ROOT)), name))
    assert not hits, hits


def test_no_env_or_key_files():
    bad = [p.name for p in _files()
           if p.name == ".env" or p.suffix in (".pem", ".key", ".pfx", ".p12")]
    assert not bad, bad


def test_no_large_files():
    big = [(str(p.relative_to(ROOT)), p.stat().st_size) for p in _files()
           if p.stat().st_size > 1_000_000]
    assert not big, big


def test_scanner_would_catch_a_token():
    fake = "gh" + "p_" + "A" * 36
    assert re.search(SECRET_PATTERNS["GitHub token"], fake)
