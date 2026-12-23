"""Tests for the Levenshtein edit distance."""

import unittest

from src.levenshtein import levenshtein


class LevenshteinTest(unittest.TestCase):
    def test_single_substitution(self) -> None:
        self.assertEqual(levenshtein("gatto", "matto"), 1)

    def test_empty_string(self) -> None:
        self.assertEqual(levenshtein("", "abc"), 3)
        self.assertEqual(levenshtein("abc", ""), 3)
        self.assertEqual(levenshtein("", ""), 0)

    def test_kitten_sitting(self) -> None:
        self.assertEqual(levenshtein("kitten", "sitting"), 3)

    def test_symmetric_and_identical(self) -> None:
        self.assertEqual(levenshtein("sitting", "kitten"), 3)
        self.assertEqual(levenshtein("abc", "abc"), 0)
        self.assertEqual(levenshtein("flaw", "lawn"), 2)


if __name__ == "__main__":
    unittest.main()
