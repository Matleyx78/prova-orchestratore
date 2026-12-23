"""Compute Fibonacci numbers."""


def fibonacci(n):
    """Return the nth Fibonacci number; reject negative indices."""
    if n < 0:
        raise ValueError("The index must be non-negative")
    current, following = 0, 1
    for _ in range(n):
        current, following = following, current + following
    return current
