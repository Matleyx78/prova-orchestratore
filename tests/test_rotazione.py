"""Tests for list rotation."""

import unittest

from src.rotazione import ruota


class TestRotazione(unittest.TestCase):
    def test_rotation_offsets(self):
        cases = [
            ([1, 2, 3, 4], 1, [4, 1, 2, 3]),
            ([1, 2, 3, 4], -1, [2, 3, 4, 1]),
            ([1, 2, 3], 5, [2, 3, 1]),
            ([1, 2, 3], -5, [3, 1, 2]),
            ([1, 2, 3], 0, [1, 2, 3]),
            ([1, 2, 3], 6, [1, 2, 3]),
            ([1], -7, [1]),
            ([], 3, []),
            ([], 0, []),
        ]
        for xs, k, expected in cases:
            with self.subTest(xs=xs, k=k):
                original = xs.copy()
                result = ruota(xs, k)
                self.assertEqual(result, expected)
                self.assertEqual(xs, original)
                self.assertIsNot(result, xs)


if __name__ == "__main__":
    unittest.main()
