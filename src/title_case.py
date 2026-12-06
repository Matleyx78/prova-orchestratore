"""Utilities for normalizing text capitalization."""


def title_case(text: str) -> str:
    """Capitalize the first character and lowercase the rest of each word."""
    return " ".join(word.capitalize() for word in text.split(" "))
