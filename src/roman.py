"""Convert integers to Roman numerals."""


def to_roman(n: int) -> str:
    """Return the standard subtractive Roman numeral for an integer in 1..3999.

    Raise ValueError for out-of-range values and non-integers, including bool.
    """
    if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= 3999:
        raise ValueError("n must be an integer between 1 and 3999")

    symbols = (
        (1000, "M"),
        (900, "CM"),
        (500, "D"),
        (400, "CD"),
        (100, "C"),
        (90, "XC"),
        (50, "L"),
        (40, "XL"),
        (10, "X"),
        (9, "IX"),
        (5, "V"),
        (4, "IV"),
        (1, "I"),
    )
    parts = []
    for value, symbol in symbols:
        count, n = divmod(n, value)
        parts.append(symbol * count)
    return "".join(parts)
