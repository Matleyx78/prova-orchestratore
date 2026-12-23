"""Tests for left and right binary insertion positions."""

import unittest

from src.ricerca import bisect_left, bisect_right


class TestRicerca(unittest.TestCase):
    def test_required_examples(self):
        self.assertEqual(bisect_left([1, 2, 2, 3], 2), 1)
        self.assertEqual(bisect_right([1, 2, 2, 3], 2), 3)
        self.assertEqual(bisect_left([], 5), 0)

    def test_empty_list(self):
        self.assertEqual(bisect_right([], 5), 0)

    def test_single_value(self):
        for value, left, right in [(1, 0, 0), (2, 0, 1), (3, 1, 1)]:
            with self.subTest(value=value):
                self.assertEqual(bisect_left([2], value), left)
                self.assertEqual(bisect_right([2], value), right)

    def test_boundaries_and_gaps(self):
        xs = [-3, -3, 0, 4, 4]
        for value, left, right in [
            (-4, 0, 0), (-3, 0, 2), (-1, 2, 2),
            (0, 2, 3), (2, 3, 3), (4, 3, 5), (5, 5, 5),
        ]:
            with self.subTest(value=value):
                self.assertEqual(bisect_left(xs, value), left)
                self.assertEqual(bisect_right(xs, value), right)
        self.assertEqual(xs, [-3, -3, 0, 4, 4])

    def test_all_equal(self):
        self.assertEqual(bisect_left([2, 2, 2], 2), 0)
        self.assertEqual(bisect_right([2, 2, 2], 2), 3)

    def test_strings(self):
        xs = ["a", "b", "b", "d"]
        self.assertEqual(bisect_left(xs, "b"), 1)
        self.assertEqual(bisect_right(xs, "b"), 3)
        self.assertEqual(bisect_left(xs, "c"), 3)
        self.assertEqual(bisect_right(xs, "c"), 3)


if __name__ == "__main__":
    unittest.main()
