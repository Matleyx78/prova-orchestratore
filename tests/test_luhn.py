"""Tests for Luhn checksum validation."""

import unittest

from src.luhn import luhn_valid


class LuhnValidTest(unittest.TestCase):
    def test_required_valid_number(self) -> None:
        self.assertTrue(luhn_valid("4539 3195 0343 6467"))

    def test_required_invalid_number(self) -> None:
        self.assertFalse(luhn_valid("8273 1232 7352 0569"))

    def test_too_few_digits(self) -> None:
        for number in ("", " ", "0", " 0 ", "7"):
            with self.subTest(number=number):
                self.assertFalse(luhn_valid(number))

    def test_invalid_characters(self) -> None:
        for number in ("12a4", "00a", "0-0", "+00", "0.0", "0\t0", "0\n0", "²0"):
            with self.subTest(number=number):
                self.assertFalse(luhn_valid(number))

    def test_spaces_are_ignored(self) -> None:
        for number in ("4539319503436467", "  4539  3195 0343 6467  ", "0  0"):
            with self.subTest(number=number):
                self.assertTrue(luhn_valid(number))

    def test_minimum_length_and_zero_sum(self) -> None:
        self.assertTrue(luhn_valid("00"))
        self.assertTrue(luhn_valid("000"))
        self.assertFalse(luhn_valid("01"))

    def test_doubling_starts_at_second_digit_from_right(self) -> None:
        # 1 * 2 + 8 = 10; 1 + 8 * 2 - 9 = 8.
        self.assertTrue(luhn_valid("18"))
        self.assertFalse(luhn_valid("81"))
        # The leading 1 is not doubled in a three-digit number.
        self.assertTrue(luhn_valid("109"))

    def test_doubled_digit_reduction(self) -> None:
        # 4 * 2 + 2 = 10; (5 * 2 - 9) + 9 = 10; (9 * 2 - 9) + 1 = 10.
        for number in ("42", "59", "91"):
            with self.subTest(number=number):
                self.assertTrue(luhn_valid(number))


if __name__ == "__main__":
    unittest.main()
