"""Placeholder; implemented in stage 2."""
from .errors import ValidationError


def expand_subdaily(rule, dtstart, kind, budget):
    raise ValidationError("HOURLY, MINUTELY and SECONDLY are not implemented yet")
    yield  # pragma: no cover
