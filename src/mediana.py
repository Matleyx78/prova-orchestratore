"""Median of a list of numbers."""

from statistics import mean


def mediana(valori: list[float]) -> float:
    """Return the median as a float, leaving the input list unchanged.

    Raise ValueError if the list is empty.
    """
    if not valori:
        raise ValueError("Median requires at least one value")

    ordered = sorted(valori)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return float(ordered[middle])
    return float(mean(ordered[middle - 1:middle + 1]))
