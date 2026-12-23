"""Tests for wrapping text at spaces."""

import unittest

from src.a_capo import wrap


class WrapTests(unittest.TestCase):
    def test_required_examples(self):
        for text, width, expected in (
            ("uno due tre", 7, ["uno due", "tre"]),
            ("lunghissima x", 4, ["lunghissima", "x"]),
            ("", 5, []),
        ):
            with self.subTest(text=text, width=width):
                self.assertEqual(wrap(text, width), expected)

    def test_exact_width_and_one_character_over(self):
        self.assertEqual(wrap("ab cd", 5), ["ab cd"])
        self.assertEqual(wrap("ab cd", 4), ["ab", "cd"])
        self.assertEqual(wrap("abcd", 4), ["abcd"])

    def test_long_words_have_their_own_lines(self):
        self.assertEqual(
            wrap("a lunghissima enorme b c", 3),
            ["a", "lunghissima", "enorme", "b c"],
        )
        self.assertEqual(wrap("a lunghissima", 3), ["a", "lunghissima"])

    def test_minimum_width(self):
        self.assertEqual(wrap("a b cd e", 1), ["a", "b", "cd", "e"])

    def test_text_fits_on_one_line(self):
        self.assertEqual(wrap("uno due tre", 20), ["uno due tre"])

    def test_multiple_line_breaks(self):
        self.assertEqual(wrap("aa bb cc dd ee", 5), ["aa bb", "cc dd", "ee"])

    def test_unicode_characters(self):
        self.assertEqual(wrap("è 🙂 ciao", 3), ["è 🙂", "ciao"])

    def test_invalid_width_even_for_empty_text(self):
        for text in ("", "uno due"):
            for width in (0, -1, -10):
                with self.subTest(text=text, width=width):
                    with self.assertRaises(ValueError):
                        wrap(text, width)


if __name__ == "__main__":
    unittest.main()
