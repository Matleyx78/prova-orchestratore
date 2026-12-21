"""Encode and decode run lengths for text without digits."""

from itertools import groupby


def rle_encode(s: str) -> str:
    """Return count/character pairs, rejecting text containing digits."""
    if any(character.isdigit() for character in s):
        raise ValueError("Text must not contain digits")
    return "".join(
        str(sum(1 for _ in run)) + character for character, run in groupby(s)
    )


def rle_decode(s: str) -> str:
    """Expand positive decimal counts followed by single non-digit characters.

    Empty input represents empty text. Raise ValueError for malformed input.
    """
    parts = []
    index = 0
    while index < len(s):
        start = index
        while index < len(s) and "0" <= s[index] <= "9":
            index += 1
        if start == index or index == len(s) or s[index].isdigit():
            raise ValueError("Each count must be followed by a non-digit character")
        count = int(s[start:index])
        if count == 0:
            raise ValueError("Run counts must be positive")
        parts.append(s[index] * count)
        index += 1
    return "".join(parts)
