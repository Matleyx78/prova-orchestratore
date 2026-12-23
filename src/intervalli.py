"""Merge overlapping or touching closed intervals."""


def merge_intervals(xs):
    """Return sorted, merged closed intervals without changing the input.

    Raise ``ValueError`` if any interval has its start after its end.
    """
    intervals = sorted(xs)
    merged = []
    for start, end in intervals:
        if start > end:
            raise ValueError("interval start must not exceed its end")
        if merged and start <= merged[-1][1]:
            previous_start, previous_end = merged[-1]
            merged[-1] = (previous_start, max(previous_end, end))
        else:
            merged.append((start, end))
    return merged
