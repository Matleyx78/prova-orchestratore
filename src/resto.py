"""Minimum number of coins needed to make an exact amount."""

from typing import Iterable, List, Optional


def resto_minimo(importo: int, monete: Iterable[int]) -> Optional[int]:
    """Return the fewest coins summing exactly to ``importo``.

    Each denomination in ``monete`` may be used any number of times.
    Return ``None`` when the amount cannot be made; ``0`` for amount ``0``.
    Raise ``ValueError`` for a negative amount or a non-positive denomination.
    """
    tagli = list(monete)
    if importo < 0:
        raise ValueError("Amount must not be negative")
    if any(taglio <= 0 for taglio in tagli):
        raise ValueError("Denominations must be positive")
    tagli = sorted(set(tagli))
    minimi: List[Optional[int]] = [0] + [None] * importo
    for parziale in range(1, importo + 1):
        migliore = None
        for taglio in tagli:
            if taglio > parziale:
                break
            precedente = minimi[parziale - taglio]
            if precedente is not None and (
                migliore is None or precedente + 1 < migliore
            ):
                migliore = precedente + 1
        minimi[parziale] = migliore
    return minimi[importo]
