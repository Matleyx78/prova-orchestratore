"""Clamp values to a closed interval."""


def clamp(x, lo, hi):
    """Return x limited to [lo, hi], raising ValueError if lo > hi."""
    if lo > hi:
        raise ValueError("lower bound must not exceed upper bound")
    return min(max(x, lo), hi)
