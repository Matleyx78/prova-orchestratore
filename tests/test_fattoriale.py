"""Tests for the factorial function."""

import unittest

from src.fattoriale import fattoriale


class TestFattoriale(unittest.TestCase):
    def test_factorials(self):
        for n, expected in ((0, 1), (1, 1), (5, 120), (20, 2432902008176640000)):
            with self.subTest(n=n):
                self.assertEqual(fattoriale(n), expected)

    def test_negative_input(self):
        with self.assertRaises(ValueError):
            fattoriale(-1)
