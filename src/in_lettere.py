"""Write integers from zero to ninety-nine in Italian."""


def in_lettere(n: int) -> str:
    """Return the lowercase Italian spelling of an integer in 0..99.

    Elide the final vowel of tens before uno and otto, and accent final
    tre in compound numbers. Raise ValueError outside the supported range.
    """
    if not isinstance(n, int) or not 0 <= n <= 99:
        raise ValueError("n must be an integer between 0 and 99")

    small = (
        "zero", "uno", "due", "tre", "quattro", "cinque", "sei", "sette",
        "otto", "nove", "dieci", "undici", "dodici", "tredici", "quattordici",
        "quindici", "sedici", "diciassette", "diciotto", "diciannove",
    )
    if n < 20:
        return small[n]

    tens = (
        "", "", "venti", "trenta", "quaranta", "cinquanta", "sessanta",
        "settanta", "ottanta", "novanta",
    )
    decade, unit = divmod(n, 10)
    prefix = tens[decade]
    if unit == 0:
        return prefix
    if unit in (1, 8):
        prefix = prefix[:-1]
    return prefix + ("tré" if unit == 3 else small[unit])
