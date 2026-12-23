"""Tests for binary conversion."""

import unittest

from src.binario import da_binario, in_binario


class BinaryConversionTest(unittest.TestCase):
    def test_format_required_values(self) -> None:
        self.assertEqual(in_binario(0), "0")
        self.assertEqual(in_binario(10), "1010")

    def test_parse_required_values(self) -> None:
        self.assertEqual(da_binario("1010"), 10)
        self.assertEqual(da_binario("0011"), 3)

    def test_zero_and_one(self) -> None:
        self.assertEqual(in_binario(1), "1")
        self.assertEqual(da_binario("1"), 1)
        self.assertEqual(da_binario("0"), 0)
        self.assertEqual(da_binario("0000"), 0)

    def test_negative_integers_raise(self) -> None:
        for n in (-1, -10):
            with self.subTest(n=n):
                with self.assertRaises(ValueError):
                    in_binario(n)

    def test_invalid_strings_raise(self) -> None:
        for s in ("102", "", "0b10", "+1", "-1", " 1", "1 ",
                  "1\n", "1_0", "1.0", "a", "１", "١"):
            with self.subTest(s=s):
                with self.assertRaises(ValueError):
                    da_binario(s)

    def test_large_integers(self) -> None:
        self.assertEqual(in_binario(2**256), "1" + "0" * 256)
        self.assertEqual(da_binario("1" * 256), 2**256 - 1)

    def test_round_trip(self) -> None:
        for n in (0, 1, 2, 3, 10, 255, 256, 257, 10**100):
            with self.subTest(n=n):
                self.assertEqual(da_binario(in_binario(n)), n)


if __name__ == "__main__":
    unittest.main()
