"""Tests for merging closed intervals."""

import unittest

from src.intervalli import merge_intervals


class MergeIntervalsTest(unittest.TestCase):
    def test_unsorted_overlapping_intervals(self):
        self.assertEqual(
            merge_intervals([(5, 6), (1, 3), (2, 4)]),
            [(1, 4), (5, 6)],
        )

    def test_touching_intervals(self):
        self.assertEqual(merge_intervals([(1, 2), (2, 3)]), [(1, 3)])

    def test_empty_input(self):
        self.assertEqual(merge_intervals([]), [])

    def test_nested_and_duplicate_intervals(self):
        self.assertEqual(
            merge_intervals([(1, 10), (2, 3), (1, 10), (1, 5)]),
            [(1, 10)],
        )

    def test_transitive_merge(self):
        self.assertEqual(
            merge_intervals([(4, 6), (1, 2), (2, 4), (5, 8)]),
            [(1, 8)],
        )

    def test_negative_and_point_intervals(self):
        self.assertEqual(
            merge_intervals([(0, 0), (-3, -1), (-1, 0), (2, 2)]),
            [(-3, 0), (2, 2)],
        )

    def test_disjoint_intervals_are_sorted(self):
        self.assertEqual(
            merge_intervals([(5, 6), (-2, -1), (1, 2)]),
            [(-2, -1), (1, 2), (5, 6)],
        )

    def test_reversed_interval_raises(self):
        for intervals in ([(3, 1)], [(0, 10), (4, 2)], [(5, 6), (3, 1)]):
            with self.subTest(intervals=intervals):
                with self.assertRaises(ValueError):
                    merge_intervals(intervals)

    def test_input_is_not_modified(self):
        intervals = [(5, 6), (1, 3), (2, 4)]
        original = intervals.copy()
        merge_intervals(intervals)
        self.assertEqual(intervals, original)


if __name__ == "__main__":
    unittest.main()
