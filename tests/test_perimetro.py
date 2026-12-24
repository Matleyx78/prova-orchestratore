"""Tests for polygon perimeters."""

import unittest

from src.perimetro import perimetro


class TestPerimetro(unittest.TestCase):
    def test_triangle(self):
        self.assertEqual(perimetro([(0, 0), (3, 0), (3, 4)]), 12.0)

    def test_square(self):
        self.assertEqual(perimetro([(0, 0), (1, 0), (1, 1), (0, 1)]), 4.0)

    def test_too_few_vertices(self):
        with self.assertRaises(ValueError):
            perimetro([(0, 0), (1, 1)])

    def test_mismatched_vertex_dimensions(self):
        with self.assertRaises(ValueError):
            perimetro([(0, 0), (1, 0), (0, 0, 1)])
