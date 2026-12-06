"""Utilities for constraining values to an interval."""


def clamp(value, low, high):
    """Return *value* constrained to the inclusive interval [low, high]."""
    if low > high:
        raise ValueError("low must not be greater than high")

    if value < low:
        return low
    if value > high:
        return high
    return value
