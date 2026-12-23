"""List rotation helpers."""


def ruota(xs, k):
    """Return a new list rotated k positions right, leaving xs unchanged."""
    if not xs:
        return []
    offset = k % len(xs)
    return xs[-offset:] + xs[:-offset]
