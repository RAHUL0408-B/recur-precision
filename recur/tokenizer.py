"""Hand-written splitter for rule text. No regular expressions, so no
backtracking attacks on hostile input."""
from .errors import ParseError

MAX_LENGTH = 4096


def split_parts(text):
    """Return a list of (NAME, value, position) from 'A=b;C=d'.

    Names are upper-cased. Raises ParseError on anything malformed.
    """
    if not isinstance(text, str):
        raise ParseError("rule must be a string")
    if len(text) > MAX_LENGTH:
        raise ParseError(f"rule is longer than {MAX_LENGTH} characters")
    for i, ch in enumerate(text):
        if ord(ch) > 126 or ord(ch) < 33:
            if ch == " " or ch == "\t":
                raise ParseError("whitespace is not allowed inside a rule", i,
                                 "remove spaces around ';' and '='")
            raise ParseError(f"illegal character {ascii(ch)}", i,
                             "only printable ASCII is allowed")
    if text == "":
        raise ParseError("rule is empty", 0, "start with FREQ=DAILY, for example")
    parts = []
    pos = 0
    for chunk in text.split(";"):
        if chunk == "":
            raise ParseError("empty rule part (stray ';')", pos)
        name, eq, value = chunk.partition("=")
        if not eq or name == "" or value == "":
            raise ParseError(f"rule part {chunk!r} must look like NAME=value", pos)
        parts.append((name.upper(), value, pos))
        pos += len(chunk) + 1
    return parts
