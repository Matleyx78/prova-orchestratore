"""Count Italian vowels, including accented ones."""

VOWELS = frozenset("aeiouàèéìòùAEIOUÀÈÉÌÒÙ")


def conta_vocali(s: str) -> int:
    """Return how many vowels (plain or accented, any case) are in ``s``."""
    return sum(char in VOWELS for char in s)
