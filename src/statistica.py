"""Descriptive statistics (package P40, card docs/schede/P40-statistica.md)."""

from collections import Counter


def mean(xs):
    if not xs:
        raise ValueError("mean of an empty list")
    return sum(xs) / len(xs)


def median(xs):
    if not xs:
        raise ValueError("median of an empty list")
    ordered = sorted(xs)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / 2


def mode(xs):
    if not xs:
        raise ValueError("mode of an empty list")
    counts = Counter(xs)
    highest_count = max(counts.values())
    return min(value for value, count in counts.items() if count == highest_count)


def variance(xs):
    if len(xs) < 2:
        raise ValueError("variance needs at least two values")
    m = mean(xs)
    return sum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def percentile(xs, p):
    if not xs:
        raise ValueError("percentile of an empty list")
    if not 0 <= p <= 100:
        raise ValueError("percentile must be between 0 and 100")
    ordered = sorted(xs)
    pos = (len(ordered) - 1) * p / 100
    low = int(pos)
    if low == len(ordered) - 1:
        return ordered[low]
    return ordered[low] + (ordered[low + 1] - ordered[low]) * (pos - low)
