"""Uppercase initials of the words in a name."""


def iniziali(nome: str) -> str:
    """Return the uppercase initials of the space-separated words, joined."""
    return "".join(word[0].upper() for word in nome.split(" ") if word)
