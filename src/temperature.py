"""Convert temperatures between Celsius and Fahrenheit."""

ABSOLUTE_ZERO_C = -273.15
ABSOLUTE_ZERO_F = -459.67


def c_to_f(c):
    """Return c degrees Celsius in Fahrenheit.

    Raise ValueError if c is below absolute zero (-273.15 °C).
    """
    if c < ABSOLUTE_ZERO_C:
        raise ValueError("temperature below absolute zero")
    return c * 9 / 5 + 32


def f_to_c(f):
    """Return f degrees Fahrenheit in Celsius.

    Raise ValueError if f is below absolute zero (-459.67 °F, i.e. -273.15 °C).
    """
    if f < ABSOLUTE_ZERO_F:
        raise ValueError("temperature below absolute zero")
    return (f - 32) * 5 / 9
