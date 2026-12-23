"""Tests for Fibonacci numbers."""

import unittest

from src.fibonacci import fibonacci


class FibonacciTests(unittest.TestCase):
    def test_known_values(self):
        for index, expected in ((0, 0), (1, 1), (10, 55), (50, 12586269025)):
            with self.subTest(index=index):
                self.assertEqual(fibonacci(index), expected)

    def test_negative_index(self):
        with self.assertRaises(ValueError):
            fibonacci(-1)
