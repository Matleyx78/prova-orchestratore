"""Tests for clock time arithmetic."""

import unittest

from src.orari import somma_orari


class SommaOrariTest(unittest.TestCase):
    def test_simple_sum(self) -> None:
        self.assertEqual(somma_orari("01:30", "00:45"), "02:15")

    def test_wraps_past_midnight(self) -> None:
        self.assertEqual(somma_orari("23:30", "01:00"), "00:30")
        self.assertEqual(somma_orari("12:00", "12:00"), "00:00")

    def test_limits(self) -> None:
        self.assertEqual(somma_orari("00:00", "00:00"), "00:00")
        self.assertEqual(somma_orari("23:59", "00:00"), "23:59")
        self.assertEqual(somma_orari("23:59", "00:01"), "00:00")
        self.assertEqual(somma_orari("23:59", "23:59"), "23:58")

    def test_invalid_format_raises(self) -> None:
        for a, b in (
            ("1:30", "00:10"),
            ("10:60", "00:00"),
            ("24:00", "00:00"),
            ("00:00", "24:00"),
            ("00:00", "0:00"),
            ("0130", "00:00"),
            ("01:30\n", "00:00"),
            ("", "00:00"),
            ("\u0661\u0662:00", "00:00"),
        ):
            with self.subTest(a=a, b=b), self.assertRaises(ValueError):
                somma_orari(a, b)


if __name__ == "__main__":
    unittest.main()
