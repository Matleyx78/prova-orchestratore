"""Parse common textual boolean values."""


def parse_bool(s):
    """Return the boolean represented by a case-insensitive, trimmed string.

    Raise ValueError for unrecognized strings.
    """
    normalized = s.strip().casefold()
    if normalized in {"sì", "si", "yes", "true", "1", "on"}:
        return True
    if normalized in {"no", "false", "0", "off"}:
        return False
    raise ValueError(f"Unrecognized boolean value: {s!r}")
