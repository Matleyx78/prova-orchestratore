"""Tests for the Caesar cipher."""

import unittest

from src.cesare import caesar


class CaesarTest(unittest.TestCase):
    def test_shift_one_keeps_case_and_punctuation(self) -> None:
        self.assertEqual(caesar("Ciao, Zeta!", 1), "Djbp, Afub!")

    def test_round_trip_with_large_shift(self) -> None:
        self.assertEqual(caesar(caesar("abc", 30), -30), "abc")

    def test_negative_and_large_shifts(self) -> None:
        self.assertEqual(caesar("abc", -1), "zab")
        self.assertEqual(caesar("XYZ", 29), "ABC")
        self.assertEqual(caesar("Hello", 26), "Hello")
        self.assertEqual(caesar("Hello", -52), "Hello")

    def test_non_ascii_letters_unchanged(self) -> None:
        self.assertEqual(caesar("é 1 ß-ä", 5), "é 1 ß-ä")
        self.assertEqual(caesar("", 3), "")


if __name__ == "__main__":
    unittest.main()
