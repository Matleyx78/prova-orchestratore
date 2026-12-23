"""Hamming distance between equal-length strings."""


def hamming(a: str, b: str) -> int:
    """Return the number of differing positions; reject unequal lengths."""
    if len(a) != len(b):
        raise ValueError("Strings must have equal lengths")
    return sum(char_a != char_b for char_a, char_b in zip(a, b))
