"""Palindrome check that ignores case, spaces, punctuation and accents."""

import unicodedata


def is_palindrome(s: str) -> bool:
    """Return True if ``s`` reads the same forwards and backwards.

    Case, spaces and punctuation are ignored, and accented letters count as
    their plain letter (for example ``à`` as ``a``). Only letters and digits
    are compared; the empty string is a palindrome.
    """
    decomposed = unicodedata.normalize("NFD", s)
    kept = [
        character.casefold()
        for character in decomposed
        if not unicodedata.combining(character) and character.isalnum()
    ]
    return kept == kept[::-1]
