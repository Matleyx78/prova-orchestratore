"""Matrix transposition."""


def trasposta(m):
    """Return the transpose of a rectangular matrix, rejecting uneven rows."""
    if not m:
        return []
    width = len(m[0])
    if any(len(row) != width for row in m):
        raise ValueError("Matrix rows must have the same length")
    return [list(column) for column in zip(*m)]
