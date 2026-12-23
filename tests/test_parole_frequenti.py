"""Tests for the most frequent words."""

import unittest

from src.parole_frequenti import parole_frequenti


class ParoleFrequentiTest(unittest.TestCase):
    def test_required_example(self) -> None:
        self.assertEqual(
            parole_frequenti("Il gatto e il cane, il gatto.", 2),
            [("il", 3), ("gatto", 2)],
        )

    def test_ties_follow_string_order(self) -> None:
        self.assertEqual(
            parole_frequenti("b a b a c", 3), [("a", 2), ("b", 2), ("c", 1)]
        )

    def test_empty_text_and_zero(self) -> None:
        self.assertEqual(parole_frequenti("", 2), [])
        self.assertEqual(parole_frequenti("x", 0), [])

    def test_negative_n(self) -> None:
        with self.assertRaises(ValueError):
            parole_frequenti("x", -1)

    def test_accented_letters_and_case(self) -> None:
        self.assertEqual(
            parole_frequenti("Perché perché, PERCHÉ è", 5),
            [("perché", 3), ("è", 1)],
        )

    def test_digits_and_underscores_separate_words(self) -> None:
        self.assertEqual(parole_frequenti("a1b_a 42", 10), [("a", 2), ("b", 1)])

    def test_unicode_numerics_separate_words(self) -> None:
        self.assertEqual(parole_frequenti("a²b", 10), [("a", 1), ("b", 1)])
        self.assertEqual(parole_frequenti("² ² gatto", 10), [("gatto", 1)])
        self.assertEqual(parole_frequenti("x½y ٣", 10), [("x", 1), ("y", 1)])

    def test_n_larger_than_word_count(self) -> None:
        self.assertEqual(
            parole_frequenti("uno due", 10), [("due", 1), ("uno", 1)]
        )


if __name__ == "__main__":
    unittest.main()
