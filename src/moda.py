"""Most frequent value of a list of numbers."""

from collections import Counter


def moda(valori):
    """Return the most frequent value of ``valori``, leaving the list unchanged.

    On a tie, return the smallest of the most frequent values.

    Raise ``ValueError`` if the list is empty.
    """
    if not valori:
        raise ValueError("the list must not be empty")
    counts = Counter(valori)
    highest = max(counts.values())
    return min(value for value, count in counts.items() if count == highest)
