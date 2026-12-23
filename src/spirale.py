"""Read the elements of a matrix in clockwise spiral order."""

from typing import List, Sequence, TypeVar

T = TypeVar("T")


def spirale(m: Sequence[Sequence[T]]) -> List[T]:
    """Return the elements of ``m`` read clockwise from the top-left corner.

    ``m`` is a list of rows. An empty matrix gives ``[]``.
    Raises ``ValueError`` if the rows have different lengths.
    """
    if not m:
        return []
    width = len(m[0])
    if any(len(row) != width for row in m):
        raise ValueError("all rows must have the same length")

    result: List[T] = []
    top, bottom = 0, len(m) - 1
    left, right = 0, width - 1
    while top <= bottom and left <= right:
        for c in range(left, right + 1):
            result.append(m[top][c])
        for r in range(top + 1, bottom + 1):
            result.append(m[r][right])
        if top < bottom:
            for c in range(right - 1, left - 1, -1):
                result.append(m[bottom][c])
        if left < right:
            for r in range(bottom - 1, top, -1):
                result.append(m[r][left])
        top += 1
        bottom -= 1
        left += 1
        right -= 1
    return result
