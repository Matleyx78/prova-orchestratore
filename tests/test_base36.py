"""Tests for base 36 conversion."""

import unittest

from src.base36 import from_base36, to_base36


class ToBase36Test(unittest.TestCase):
    def test_required_values(self) -> None:
        self.assertEqual(to_base36(0), "0")
        self.assertEqual(to_base36(35), "z")
        self.assertEqual(to_base36(36), "10")

    def test_larger_values(self) -> None:
        self.assertEqual(to_base36(1295), "zz")
        self.assertEqual(to_base36(1296), "100")

    def test_negative_raises(self) -> None:
        with self.assertRaises(ValueError):
            to_base36(-1)


class FromBase36Test(unittest.TestCase):
    def test_required_values(self) -> None:
        self.assertEqual(from_base36("ZZ"), 1295)
        with self.assertRaises(ValueError):
            from_base36("-1")

    def test_lower_and_mixed_case(self) -> None:
        self.assertEqual(from_base36("zz"), 1295)
        self.assertEqual(from_base36("0"), 0)
        self.assertEqual(from_base36("10"), 36)
        self.assertEqual(from_base36("aZ"), 395)

    def test_invalid_characters_raise(self) -> None:
        for text in ("+1", " 1", "1_0", "", "é", "1.0"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    from_base36(text)

    def test_round_trip(self) -> None:
        for n in (0, 1, 35, 36, 12345, 10**20):
            with self.subTest(n=n):
                self.assertEqual(from_base36(to_base36(n)), n)


if __name__ == "__main__":
    unittest.main()
