"""Tests for matrix transposition."""

import unittest

from src.trasposta import trasposta


class TestTrasposta(unittest.TestCase):
    def test_rectangular_matrix(self):
        self.assertEqual(
            trasposta([[1, 2, 3], [4, 5, 6]]),
            [[1, 4], [2, 5], [3, 6]],
        )

    def test_single_element(self):
        self.assertEqual(trasposta([[7]]), [[7]])

    def test_empty_matrices(self):
        for matrix in ([], [[]], [[], []]):
            with self.subTest(matrix=matrix):
                self.assertEqual(trasposta(matrix), [])

    def test_uneven_rows(self):
        for matrix in ([[1, 2], [3]], [[1], [2, 3]], [[], [1]], [[1], []]):
            with self.subTest(matrix=matrix):
                with self.assertRaises(ValueError):
                    trasposta(matrix)

    def test_single_row_and_column(self):
        self.assertEqual(trasposta([[1, 2, 3]]), [[1], [2], [3]])
        self.assertEqual(trasposta([[1], [2], [3]]), [[1, 2, 3]])

    def test_input_is_preserved(self):
        matrix = [[1, 2], [3, 4]]
        result = trasposta(matrix)
        self.assertEqual(matrix, [[1, 2], [3, 4]])
        result[0][0] = 9
        self.assertEqual(matrix, [[1, 2], [3, 4]])
