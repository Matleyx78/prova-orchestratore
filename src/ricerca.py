"""Binary searches for insertion positions in sorted lists."""


def bisect_left(xs, x):
    """Return the insertion index before any values equal to x."""
    lo, hi = 0, len(xs)
    while lo < hi:
        mid = (lo + hi) // 2
        if xs[mid] < x:
            lo = mid + 1
        else:
            hi = mid
    return lo


def bisect_right(xs, x):
    """Return the insertion index after any values equal to x."""
    lo, hi = 0, len(xs)
    while lo < hi:
        mid = (lo + hi) // 2
        if x < xs[mid]:
            hi = mid
        else:
            lo = mid + 1
    return lo
