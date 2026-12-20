"""Gregorian calendar helpers: leap years and days in a month."""

_DAYS = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def is_leap(year: int) -> bool:
    """Return True if year is a leap year in the Gregorian calendar.

    A year is leap if divisible by 4, except century years, which are leap
    only if divisible by 400.
    """
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)


def days_in_month(year: int, month: int) -> int:
    """Return the number of days in the given month (1-12) of year.

    Raises ValueError if month is outside 1-12.
    """
    if not 1 <= month <= 12:
        raise ValueError(f"month must be in 1-12, got {month}")
    if month == 2 and is_leap(year):
        return 29
    return _DAYS[month - 1]
