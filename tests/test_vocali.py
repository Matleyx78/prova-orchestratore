"""Tests for the vowel counter."""

import unittest

from src.vocali import conta_vocali


class ContaVocaliTest(unittest.TestCase):
    def test_required_examples(self) -> None:
        self.assertEqual(conta_vocali("Perché no?"), 3)
        self.assertEqual(conta_vocali("città"), 2)
        self.assertEqual(conta_vocali("È così"), 3)
        self.assertEqual(conta_vocali("AEIOU xyz"), 5)
        self.assertEqual(conta_vocali(""), 0)

    def test_all_accented_vowels_both_cases(self) -> None:
        self.assertEqual(conta_vocali("àèéìòù"), 6)
        self.assertEqual(conta_vocali("ÀÈÉÌÒÙ"), 6)

    def test_no_vowels(self) -> None:
        self.assertEqual(conta_vocali("xyz 123 !?"), 0)


if __name__ == "__main__":
    unittest.main()
