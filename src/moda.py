"""Most frequent value of a list of numbers."""

from collections import Counter


def moda(valori):
    """Return the most frequent value of ``valori``, leaving the list unchanged.

    Which value is returned on a tie is not specified yet.

    Raise ``ValueError`` if the list is empty.
    """
    if not valori:
        raise ValueError("the list must not be empty")
    return Counter(valori).most_common(1)[0][0]
