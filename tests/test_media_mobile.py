"""Tests for moving averages."""

import unittest

from src.media_mobile import media_mobile


class TestMediaMobile(unittest.TestCase):
    def test_consecutive_windows(self):
        self.assertEqual(media_mobile([1, 2, 3, 4], 2), [1.5, 2.5, 3.5])

    def test_single_element_window(self):
        self.assertEqual(media_mobile([5], 1), [5])
        self.assertEqual(media_mobile([3, -2, 0], 1), [3, -2, 0])

    def test_window_exceeding_input_length(self):
        self.assertEqual(media_mobile([1, 2], 3), [])

    def test_nonpositive_window(self):
        for k in (0, -1, -3):
            for xs in ([1, 2, 3], []):
                with self.subTest(k=k, xs=xs):
                    with self.assertRaises(ValueError):
                        media_mobile(xs, k)

    def test_empty_input(self):
        self.assertEqual(media_mobile([], 1), [])

    def test_window_equal_to_input_length(self):
        self.assertEqual(media_mobile([1, 2, 6], 3), [3])

    def test_negative_and_fractional_values(self):
        self.assertEqual(media_mobile([-1.5, 0, 2.5, -3], 2),
                         [-0.75, 1.25, -0.25])

    def test_input_is_unchanged(self):
        xs = [4, 1, 7]
        self.assertEqual(media_mobile(xs, 2), [2.5, 4])
        self.assertEqual(xs, [4, 1, 7])


if __name__ == "__main__":
    unittest.main()
