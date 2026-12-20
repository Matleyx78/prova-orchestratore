"""Tests for standard subtractive Roman numerals."""

import unittest

from src.roman import to_roman


class ToRomanTest(unittest.TestCase):
    def test_required_examples(self) -> None:
        for value, expected in (
            (1, "I"),
            (4, "IV"),
            (9, "IX"),
            (1994, "MCMXCIV"),
            (3999, "MMMCMXCIX"),
        ):
            with self.subTest(value=value):
                self.assertEqual(to_roman(value), expected)

    def test_symbols_and_subtractive_pairs(self) -> None:
        for value, expected in (
            (5, "V"),
            (10, "X"),
            (40, "XL"),
            (50, "L"),
            (90, "XC"),
            (100, "C"),
            (400, "CD"),
            (500, "D"),
            (900, "CM"),
            (1000, "M"),
            (3888, "MMMDCCCLXXXVIII"),
        ):
            with self.subTest(value=value):
                self.assertEqual(to_roman(value), expected)

    def test_out_of_range(self) -> None:
        for value in (-1000, -1, 0, 4000, 10000):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    to_roman(value)

    def test_non_integers(self) -> None:
        for value in (True, False, 1.0, 3.5, "4", None, [], {}, 1 + 0j):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    to_roman(value)


if __name__ == "__main__":
    unittest.main()
