"""Caesar cipher on ASCII letters."""


def caesar(text: str, shift: int) -> str:
    """Shift ASCII letters by ``shift`` positions, preserving case.

    The shift may be negative or larger than 26. Every character other than
    ``a``-``z`` and ``A``-``Z`` is left unchanged.
    """
    result = []
    for character in text:
        if "a" <= character <= "z":
            base = ord("a")
        elif "A" <= character <= "Z":
            base = ord("A")
        else:
            result.append(character)
            continue
        result.append(chr(base + (ord(character) - base + shift) % 26))
    return "".join(result)
