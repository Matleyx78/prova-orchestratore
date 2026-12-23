"""Compare strings for anagrams, ignoring case and spaces."""

from collections import Counter


def sono_anagrammi(a, b):
    """Return whether both strings have the same counts after normalization."""
    return Counter(a.lower().replace(" ", "")) == Counter(
        b.lower().replace(" ", "")
    )
