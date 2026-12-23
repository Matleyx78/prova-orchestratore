"""Moving averages of consecutive windows."""


def media_mobile(xs, k):
    """Return each consecutive k-element window's mean, in input order.

    Raise ValueError if k is less than one. Return an empty list if k
    exceeds the number of input elements.
    """
    if k < 1:
        raise ValueError("Window size must be at least one")
    return [sum(xs[start:start + k]) / k for start in range(len(xs) - k + 1)]
