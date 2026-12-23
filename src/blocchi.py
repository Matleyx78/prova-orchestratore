"""Split a sequence into fixed-size chunks."""

from typing import List, Sequence, TypeVar

T = TypeVar("T")


def chunked(seq: Sequence[T], n: int) -> List[List[T]]:
    """Split ``seq`` into lists of ``n`` elements; the last may be shorter.

    Raise ``ValueError`` if ``n`` is less than 1.
    """
    if n < 1:
        raise ValueError("n must be at least 1")
    return [list(seq[i:i + n]) for i in range(0, len(seq), n)]
