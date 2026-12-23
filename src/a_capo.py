"""Wrap text at spaces without splitting words."""


def wrap(text: str, width: int) -> list[str]:
    """Return lines of at most width characters, keeping long words intact.

    Words are separated by spaces and joined with a single space on each line.
    A word longer than width occupies its own line. Reject widths below one.
    """
    if width < 1:
        raise ValueError("width must be at least one")

    lines = []
    words = []
    length = 0
    for word in text.split(" "):
        if not word:
            continue
        if words and length + 1 + len(word) > width:
            lines.append(" ".join(words))
            words = []
            length = 0
        length += len(word) + bool(words)
        words.append(word)
    if words:
        lines.append(" ".join(words))
    return lines
