"""Perimeter of a closed polygon."""

from itertools import pairwise

from src import solid_space  # noqa: F401
from solid.distanza import distanza


def perimetro(punti):
    """Return the perimeter, raising ValueError for fewer than three vertices."""
    vertices = tuple(punti)
    if len(vertices) < 3:
        raise ValueError("A polygon requires at least three vertices")

    consecutive = sum(distanza(start, end) for start, end in pairwise(vertices))
    return consecutive + distanza(vertices[-1], vertices[0])
