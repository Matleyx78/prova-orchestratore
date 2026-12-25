"""Distance of a point from the midpoint of a segment."""

from collections.abc import Sequence

from src import solid_space  # noqa: F401
from solid.norma import norma
from solid.punto_medio import punto_medio


def dal_medio(punto: Sequence[float], a: Sequence[float], b: Sequence[float]) -> float:
    """Return the Euclidean distance between punto and the midpoint of a and b.

    Raise ValueError if the points have different numbers of coordinates, or
    none at all.
    """
    medio = punto_medio(a, b)
    if len(punto) != len(medio):
        raise ValueError("points with different numbers of coordinates")
    return norma([x - m for x, m in zip(punto, medio)])
