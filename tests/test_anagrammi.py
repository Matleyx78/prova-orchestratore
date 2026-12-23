"""Tests for case- and space-insensitive anagram comparison."""

import unittest

from src.anagrammi import sono_anagrammi


class AnagramTests(unittest.TestCase):
    def test_required_examples(self):
        for a, b, expected in (
            ("Roma", "amor", True),
            ("calendario", "locandiera", True),
            ("Dormitory", "dirty room", True),
            ("gatto", "gatti", False),
        ):
            with self.subTest(a=a, b=b):
                self.assertIs(sono_anagrammi(a, b), expected)

    def test_repeated_letters_must_have_equal_counts(self):
        self.assertIs(sono_anagrammi("aab", "abb"), False)
        self.assertIs(sono_anagrammi("aab", "baa"), True)
        self.assertIs(sono_anagrammi("ab", "aab"), False)

    def test_empty_and_space_only_strings(self):
        self.assertIs(sono_anagrammi("", ""), True)
        self.assertIs(sono_anagrammi("   ", ""), True)
        self.assertIs(sono_anagrammi("", "a"), False)

    def test_spaces_and_case_in_both_inputs(self):
        self.assertIs(sono_anagrammi(" A b A ", "a A B"), True)
