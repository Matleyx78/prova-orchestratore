"""Utilities for decimal digits."""


def digit_sum(n: int) -> int:
    """Return the sum of the decimal digits of the absolute value of ``n``."""
    if isinstance(n, bool) or not isinstance(n, int):
        raise TypeError("n must be an integer")

    return sum(int(digit) for digit in str(abs(n)))
