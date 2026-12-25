"""Tests for the median of a list of numbers."""

import unittest

from src.mediana import mediana


class TestMediana(unittest.TestCase):
    def test_returns_median_as_float(self):
        for values, expected in (([3, 1, 2], 2.0), ([4, 1, 3, 2], 2.5), ([7], 7.0)):
            with self.subTest(values=values):
                result = mediana(values)
                self.assertEqual(result, expected)
                self.assertIsInstance(result, float)

    def test_input_is_unchanged(self):
        values = [4, 1, 3, 2]
        mediana(values)
        self.assertEqual(values, [4, 1, 3, 2])

    def test_empty_input(self):
        with self.assertRaises(ValueError):
            mediana([])

    def test_even_length_with_large_floats(self):
        self.assertEqual(mediana([1e308, 1e308]), 1e308)
