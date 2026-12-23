"""Tests for reading a matrix in spiral order."""

import unittest

from src.spirale import spirale


class SpiraleTest(unittest.TestCase):
    def test_square_matrix(self) -> None:
        self.assertEqual(
            spirale([[1, 2, 3], [4, 5, 6], [7, 8, 9]]),
            [1, 2, 3, 6, 9, 8, 7, 4, 5],
        )

    def test_wide_matrix(self) -> None:
        self.assertEqual(
            spirale([[1, 2, 3, 4], [5, 6, 7, 8]]), [1, 2, 3, 4, 8, 7, 6, 5]
        )

    def test_single_column(self) -> None:
        self.assertEqual(spirale([[1], [2], [3]]), [1, 2, 3])

    def test_single_row_and_single_element(self) -> None:
        self.assertEqual(spirale([[1, 2, 3]]), [1, 2, 3])
        self.assertEqual(spirale([[7]]), [7])

    def test_tall_and_larger_matrices(self) -> None:
        self.assertEqual(spirale([[1, 2], [3, 4], [5, 6]]), [1, 2, 4, 6, 5, 3])
        self.assertEqual(
            spirale([[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]]),
            [1, 2, 3, 4, 8, 12, 16, 15, 14, 13, 9, 5, 6, 7, 11, 10],
        )

    def test_empty_matrix(self) -> None:
        self.assertEqual(spirale([]), [])

    def test_ragged_rows(self) -> None:
        with self.assertRaises(ValueError):
            spirale([[1, 2], [3]])
        with self.assertRaises(ValueError):
            spirale([[1], [2, 3]])

    def test_input_not_modified(self) -> None:
        m = [[1, 2], [3, 4]]
        spirale(m)
        self.assertEqual(m, [[1, 2], [3, 4]])


if __name__ == "__main__":
    unittest.main()
