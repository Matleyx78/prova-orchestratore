"""Most frequent words in a text."""

import re
from collections import Counter

_WORD = re.compile(r"[^\W\d_]+")


def parole_frequenti(testo: str, n: int) -> list[tuple[str, int]]:
    """Return the ``n`` most frequent words as ``(word, count)`` pairs.

    A word is a run of letters (accented ones included), compared in
    lowercase. Ties are broken by Python string order. Raise ``ValueError``
    when ``n`` is negative.
    """
    if n < 0:
        raise ValueError("n must not be negative")
    counts = Counter(word.lower() for word in _WORD.findall(testo))
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return ranked[:n]
