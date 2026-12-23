"""Arithmetic on clock times in ``HH:MM`` format."""

import re

_TIME = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")


def _to_minutes(time: str) -> int:
    """Return the minutes since midnight of ``time``, validating its format."""
    match = _TIME.fullmatch(time) if isinstance(time, str) else None
    if match is None:
        raise ValueError(f"invalid time {time!r}: expected 'HH:MM'")
    return int(match.group(1)) * 60 + int(match.group(2))


def somma_orari(a: str, b: str) -> str:
    """Return the sum of the times ``a`` and ``b`` as ``"HH:MM"``, modulo 24 hours.

    Both times must be ``"HH:MM"`` with exactly two digits each, hours from
    00 to 23 and minutes from 00 to 59; otherwise ``ValueError`` is raised.
    """
    total = (_to_minutes(a) + _to_minutes(b)) % (24 * 60)
    hours, minutes = divmod(total, 60)
    return f"{hours:02d}:{minutes:02d}"
