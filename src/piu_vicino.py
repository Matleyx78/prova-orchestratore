"""Find the candidate nearest to a point."""

from collections.abc import Iterable, Sequence

from src import solid_space  # noqa: F401
from solid.distanza import distanza


def piu_vicino(
    punto: Sequence[float], candidati: Iterable[Sequence[float]]
) -> Sequence[float]:
    """Return the element of candidati nearest to punto, the first one on a tie.

    Raise ValueError if candidati is empty, or if a candidate and punto have
    different numbers of coordinates.
    """
    # min() keeps the first of equal elements and raises ValueError on none.
    return min(candidati, key=lambda candidato: distanza(punto, candidato))
