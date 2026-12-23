"""Prime numbers up to a limit."""


def primi_fino_a(n: int) -> list[int]:
    """Return the sorted primes less than or equal to ``n`` (empty if n < 2)."""
    if n < 2:
        return []
    sieve = [True] * (n + 1)
    sieve[0] = sieve[1] = False
    i = 2
    while i * i <= n:
        if sieve[i]:
            for multiple in range(i * i, n + 1, i):
                sieve[multiple] = False
        i += 1
    return [k for k, is_prime in enumerate(sieve) if is_prime]
