"""Validate ISBN-13 codes."""


def isbn13_valido(testo: object) -> bool:
    """Return whether testo is a valid ISBN-13, ignoring spaces and hyphens.

    Exactly 13 ASCII digits are required, and their sum, weighted 1 and 3
    alternately from the first digit, must be a multiple of 10. The prefix
    (978 or 979) is not checked. Anything that is not a string is not valid.
    """
    if not isinstance(testo, str):
        return False

    digits = testo.replace(" ", "").replace("-", "")
    if len(digits) != 13 or not (digits.isascii() and digits.isdigit()):
        return False

    total = sum(
        int(digit) * (3 if position % 2 else 1)
        for position, digit in enumerate(digits)
    )
    return total % 10 == 0
