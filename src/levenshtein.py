"""Levenshtein edit distance."""


def levenshtein(a: str, b: str) -> int:
    """Return the minimum number of single-character edits from ``a`` to ``b``.

    An edit is an insertion, a deletion or a substitution of one character.
    """
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, start=1):
        current = [i]
        for j, char_b in enumerate(b, start=1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (char_a != char_b),
                )
            )
        previous = current
    return previous[-1]
