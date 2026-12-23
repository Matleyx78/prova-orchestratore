"""Tests for primes up to a limit."""

import unittest

from src.primi import primi_fino_a


class PrimiTest(unittest.TestCase):
    def test_required_examples(self) -> None:
        self.assertEqual(primi_fino_a(10), [2, 3, 5, 7])
        self.assertEqual(primi_fino_a(2), [2])
        self.assertEqual(primi_fino_a(1), [])

    def test_count_up_to_100(self) -> None:
        self.assertEqual(len(primi_fino_a(100)), 25)

    def test_below_two_is_empty(self) -> None:
        for n in (0, -1, -10):
            with self.subTest(n=n):
                self.assertEqual(primi_fino_a(n), [])

    def test_limit_is_inclusive(self) -> None:
        self.assertEqual(primi_fino_a(3), [2, 3])
        self.assertEqual(primi_fino_a(29)[-1], 29)
        self.assertEqual(primi_fino_a(28)[-1], 23)


if __name__ == "__main__":
    unittest.main()
