"""Tests for gcd and lcm."""

import unittest

from src.mcd_mcm import gcd, lcm


class GcdTests(unittest.TestCase):
    def test_required_cases(self):
        for a, b, expected in [(12, 18, 6), (-4, 6, 2), (0, 0, 0)]:
            with self.subTest(a=a, b=b):
                self.assertEqual(gcd(a, b), expected)

    def test_signs_and_zero(self):
        for a, b, expected in [(-12, -18, 6), (0, -7, 7), (7, 0, 7)]:
            with self.subTest(a=a, b=b):
                self.assertEqual(gcd(a, b), expected)


class LcmTests(unittest.TestCase):
    def test_required_cases(self):
        for a, b, expected in [(4, 6, 12), (0, 5, 0)]:
            with self.subTest(a=a, b=b):
                self.assertEqual(lcm(a, b), expected)

    def test_signs_and_zero(self):
        for a, b, expected in [(-4, 6, 12), (-4, -6, 12), (5, 0, 0), (0, 0, 0)]:
            with self.subTest(a=a, b=b):
                self.assertEqual(lcm(a, b), expected)


if __name__ == "__main__":
    unittest.main()
