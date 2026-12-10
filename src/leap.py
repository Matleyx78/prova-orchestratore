"""Gregorian calendar leap-year calculations."""


def is_leap_year(year: int) -> bool:
    """Return whether ``year`` is a leap year in the Gregorian calendar.

    Raises:
        ValueError: If ``year`` is less than 1.
    """
    if year < 1:
        raise ValueError("year must be at least 1")

    return year % 400 == 0 or (year % 4 == 0 and year % 100 != 0)
