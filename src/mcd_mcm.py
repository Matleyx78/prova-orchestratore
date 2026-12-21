"""Greatest common divisor and least common multiple of integers."""


def gcd(a, b):
    """Return the non-negative greatest common divisor of a and b.

    gcd(0, 0) is 0.
    """
    a, b = abs(a), abs(b)
    while b:
        a, b = b, a % b
    return a


def lcm(a, b):
    """Return the non-negative least common multiple of a and b.

    lcm(0, x) is 0.
    """
    if a == 0 or b == 0:
        return 0
    return abs(a) // gcd(a, b) * abs(b)
