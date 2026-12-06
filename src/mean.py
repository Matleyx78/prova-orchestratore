"""Arithmetic mean of numeric sequences."""


def mean(values):
    """Return the arithmetic mean, raising ValueError for an empty sequence."""
    if len(values) == 0:
        raise ValueError("mean requires a non-empty sequence")
    return sum(values) / len(values)
