"""Most frequent words in a text."""

from collections import Counter
from itertools import groupby


def _words(testo: str) -> list[str]:
    """Split ``testo`` into runs of letters (``str.isalpha``), in lowercase.

    Any other character, including Unicode numerics such as ``"²"``,
    separates words.
    """
    return [
        "".join(run).lower()
        for is_letter, run in groupby(testo, key=str.isalpha)
        if is_letter
    ]


def parole_frequenti(testo: str, n: int) -> list[tuple[str, int]]:
    """Return the ``n`` most frequent words as ``(word, count)`` pairs.

    A word is a run of letters (accented ones included), compared in
    lowercase. Ties are broken by Python string order. Raise ``ValueError``
    when ``n`` is negative.
    """
    if n < 0:
        raise ValueError("n must not be negative")
    counts = Counter(_words(testo))
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return ranked[:n]
