"""Palindrome check that ignores case, spaces, punctuation and accents."""

import unicodedata


def is_palindrome(s: str) -> bool:
    """Return True if ``s`` reads the same forwards and backwards.

    Case, spaces and punctuation are ignored, and accented letters count as
    their plain letter (for example ``à`` as ``a``). Only letters and digits
    are compared; the empty string is a palindrome.
    """
    decomposed = unicodedata.normalize("NFD", s)
    # Join before comparing: casefold() can expand one character into several
    # letters (for example "ß" into "ss"), so the comparison must be made on
    # the resulting string, not on the list of original characters.
    kept = "".join(
        character.casefold()
        for character in decomposed
        if not unicodedata.combining(character) and character.isalnum()
    )
    return kept == kept[::-1]
