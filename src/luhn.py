"""Validate decimal numbers using the Luhn checksum."""


def luhn_valid(number: str) -> bool:
    """Return whether number has a valid Luhn checksum, ignoring spaces.

    At least two digits are required. Characters other than decimal digits
    and ordinary spaces make the number invalid.
    """
    digits = number.replace(" ", "")
    if len(digits) < 2 or not digits.isdecimal():
        return False

    total = 0
    for position, character in enumerate(reversed(digits)):
        digit = int(character)
        if position % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0
