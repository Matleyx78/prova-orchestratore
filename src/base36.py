"""Base 36 conversion for non-negative integers."""

_DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"


def to_base36(n: int) -> str:
    """Return ``n`` in base 36 with the lowercase digits ``0-9a-z``.

    Raise ``ValueError`` if ``n`` is negative.
    """
    if n < 0:
        raise ValueError("n must be non-negative")
    if n == 0:
        return "0"
    digits = []
    while n:
        n, remainder = divmod(n, 36)
        digits.append(_DIGITS[remainder])
    return "".join(reversed(digits))


def from_base36(s: str) -> int:
    """Parse the base 36 string ``s``; letters may be upper or lower case.

    Raise ``ValueError`` if ``s`` is empty or contains any character outside
    ``0-9``, ``a-z`` and ``A-Z`` (signs and whitespace included).
    """
    if not s:
        raise ValueError("empty string")
    value = 0
    for character in s:
        digit = _DIGITS.find(character.lower()) if character.isascii() else -1
        if digit < 0:
            raise ValueError(f"invalid base 36 digit: {character!r}")
        value = value * 36 + digit
    return value
