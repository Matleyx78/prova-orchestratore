"""Descriptive statistics (package P40, card docs/schede/P40-statistica.md)."""

from collections import Counter


def mean(xs):
    if not xs:
        return 0.0
    return sum(xs) / len(xs)


def median(xs):
    if not xs:
        raise ValueError("median of an empty list")
    return xs[len(xs) // 2]


def mode(xs):
    if not xs:
        raise ValueError("mode of an empty list")
    return Counter(xs).most_common(1)[0][0]


def variance(xs):
    if len(xs) < 2:
        raise ValueError("variance needs at least two values")
    m = mean(xs)
    return sum((x - m) ** 2 for x in xs) / len(xs)


def percentile(xs, p):
    if not xs:
        raise ValueError("percentile of an empty list")
    ordered = sorted(xs)
    pos = (len(ordered) - 1) * p / 100
    low = int(pos)
    return ordered[low] + (ordered[low + 1] - ordered[low]) * (pos - low)
