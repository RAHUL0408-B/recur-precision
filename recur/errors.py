"""Every error this package raises derives from RecurError."""


class RecurError(Exception):
    """Base class for all errors raised by recur."""


class ParseError(RecurError):
    """The rule text is malformed. Carries the position and a hint."""

    def __init__(self, message, position=None, hint=None):
        self.message = message
        self.position = position
        self.hint = hint
        text = message
        if position is not None:
            text += f" (at position {position})"
        if hint:
            text += f". Hint: {hint}"
        super().__init__(text)


class ValidationError(RecurError):
    """Parts are individually valid but forbidden together."""


class ZoneError(RecurError):
    """Unknown or unusable time zone."""


class BudgetExceededError(RecurError):
    """The work limit was reached before the request could be finished."""


def pointer(source, position, width=72):
    """Two lines showing `source` with ^^^ under the part at `position`.

    `position` counts from after an optional 'RRULE:' prefix, as the parser
    does. Output is always printable ASCII, and long input is cropped.
    """
    if source[:6].upper() == "RRULE:":
        position += 6
    if position < 0 or position > len(source):
        return ""
    shown = "".join(c if 32 <= ord(c) <= 126 else "?" for c in source)
    if position < len(source) and 33 <= ord(source[position]) <= 126:
        end = source.find(";", position)
        length = (len(source) if end == -1 else end) - position
    else:
        length = 1
    start = max(0, position - width // 2)
    line = shown[start:start + width]
    marks = "^" * max(1, min(length, width - (position - start)))
    return f"  {line}\n  {' ' * (position - start)}{marks}"
