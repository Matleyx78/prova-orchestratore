"""Tests for the minimum coin change."""

import unittest

from src.resto import resto_minimo


class RestoMinimoTest(unittest.TestCase):
    def test_required_examples(self) -> None:
        self.assertEqual(resto_minimo(11, [1, 2, 5]), 3)
        self.assertEqual(resto_minimo(6, [1, 3, 4]), 2)

    def test_impossible_amount(self) -> None:
        self.assertIsNone(resto_minimo(3, [2]))
        self.assertIsNone(resto_minimo(1, []))

    def test_zero_amount(self) -> None:
        self.assertEqual(resto_minimo(0, [1]), 0)
        self.assertEqual(resto_minimo(0, []), 0)

    def test_invalid_input(self) -> None:
        with self.assertRaises(ValueError):
            resto_minimo(-1, [1])
        with self.assertRaises(ValueError):
            resto_minimo(5, [0, 1])
        with self.assertRaises(ValueError):
            resto_minimo(5, [-2, 1])

    def test_duplicates_and_unsorted_denominations(self) -> None:
        self.assertEqual(resto_minimo(12, [5, 1, 5, 6]), 2)


if __name__ == "__main__":
    unittest.main()
