"""Tests for duration formatting."""

import unittest

from src.durata import format_duration


class FormatDurationTest(unittest.TestCase):
    def test_all_parts(self) -> None:
        self.assertEqual(format_duration(3723), "1 h 2 min 3 s")

    def test_zero_parts_omitted(self) -> None:
        self.assertEqual(format_duration(60), "1 min")
        self.assertEqual(format_duration(3600), "1 h")
        self.assertEqual(format_duration(3605), "1 h 5 s")
        self.assertEqual(format_duration(59), "59 s")

    def test_zero(self) -> None:
        self.assertEqual(format_duration(0), "0 s")

    def test_hours_do_not_wrap(self) -> None:
        self.assertEqual(format_duration(90000), "25 h")

    def test_negative_raises(self) -> None:
        with self.assertRaises(ValueError):
            format_duration(-1)


if __name__ == "__main__":
    unittest.main()
