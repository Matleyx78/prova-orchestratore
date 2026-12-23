"""Human-readable formatting of durations."""


def format_duration(seconds: int) -> str:
    """Format ``seconds`` as hours, minutes and seconds, e.g. ``"1 h 2 min 3 s"``.

    Parts equal to zero are omitted; a zero duration is ``"0 s"``.
    Raises ``ValueError`` if ``seconds`` is negative.
    """
    if seconds < 0:
        raise ValueError("duration must not be negative")
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    parts = [
        f"{value} {unit}"
        for value, unit in ((hours, "h"), (minutes, "min"), (secs, "s"))
        if value
    ]
    return " ".join(parts) if parts else "0 s"
