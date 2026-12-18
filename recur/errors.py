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
