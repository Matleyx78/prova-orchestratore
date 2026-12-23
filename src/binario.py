"""Binary conversion for non-negative integers."""


def in_binario(n: int) -> str:
    """Return the binary digits of ``n`` without a prefix.

    Raise ``ValueError`` if ``n`` is negative.
    """
    if n < 0:
        raise ValueError("n must be non-negative")
    return format(n, "b")


def da_binario(s: str) -> int:
    """Parse binary digits, allowing leading zeroes.

    Raise ``ValueError`` if ``s`` is empty or contains anything but 0 and 1.
    """
    if not s or any(character not in "01" for character in s):
        raise ValueError("s must contain only binary digits")
    return int(s, 2)
