"""Tests for chunked."""

import unittest

from src.blocchi import chunked


class ChunkedTest(unittest.TestCase):
    def test_last_chunk_shorter(self) -> None:
        self.assertEqual(chunked([1, 2, 3, 4, 5], 2), [[1, 2], [3, 4], [5]])

    def test_empty_sequence(self) -> None:
        self.assertEqual(chunked([], 3), [])

    def test_exact_division_and_large_n(self) -> None:
        self.assertEqual(chunked([1, 2, 3, 4], 2), [[1, 2], [3, 4]])
        self.assertEqual(chunked([1, 2], 5), [[1, 2]])
        self.assertEqual(chunked((1, 2, 3), 1), [[1], [2], [3]])

    def test_n_below_one_raises(self) -> None:
        with self.assertRaises(ValueError):
            chunked([1], 0)
        with self.assertRaises(ValueError):
            chunked([1], -1)


if __name__ == "__main__":
    unittest.main()
