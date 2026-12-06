"""Median calculation."""

from collections.abc import Sequence


def median(values: Sequence[float]) -> float:
    """Return the median of a non-empty sequence of numbers."""
    if not values:
        raise ValueError("median requires a non-empty sequence")

    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2
