"""Compute factorials of non-negative integers."""


def fattoriale(n):
    """Return the product of integers from 1 to n; reject negative n."""
    if n < 0:
        raise ValueError("n must be non-negative")
    result = 1
    for factor in range(1, n + 1):
        result *= factor
    return result
