"""Tests for clamping values to a closed interval."""

import unittest

from src.clamp import clamp


class ClampTests(unittest.TestCase):
    def test_values_inside_and_outside_interval(self):
        for value, expected in [(5, 3), (-1, 0), (2, 2)]:
            with self.subTest(value=value):
                self.assertEqual(clamp(value, 0, 3), expected)

    def test_closed_endpoints(self):
        for value in (0, 3):
            with self.subTest(value=value):
                self.assertEqual(clamp(value, 0, 3), value)

    def test_equal_bounds(self):
        for value in (-1, 2, 5):
            with self.subTest(value=value):
                self.assertEqual(clamp(value, 2, 2), 2)

    def test_reversed_bounds(self):
        with self.assertRaises(ValueError):
            clamp(1, 3, 0)
