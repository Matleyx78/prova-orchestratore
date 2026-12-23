"""Tests for the Hamming distance."""

import unittest

from src.hamming import hamming


class HammingTest(unittest.TestCase):
    def test_required_example(self) -> None:
        self.assertEqual(hamming("karolin", "kathrin"), 3)

    def test_empty_strings(self) -> None:
        self.assertEqual(hamming("", ""), 0)

    def test_unequal_lengths(self) -> None:
        for a, b in (("a", "ab"), ("ab", "a"), ("", "a"), ("a", "")):
            with self.subTest(a=a, b=b):
                with self.assertRaises(ValueError):
                    hamming(a, b)

    def test_identical_and_fully_different_strings(self) -> None:
        self.assertEqual(hamming("abc", "abc"), 0)
        self.assertEqual(hamming("abc", "xyz"), 3)

    def test_unicode_and_symmetry(self) -> None:
        self.assertEqual(hamming("caffè", "caffe"), 1)
        self.assertEqual(hamming("caffe", "caffè"), 1)


if __name__ == "__main__":
    unittest.main()
