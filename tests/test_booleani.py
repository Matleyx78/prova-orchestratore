"""Tests for textual boolean parsing."""

import unittest

from src.booleani import parse_bool


class TestParseBool(unittest.TestCase):
    def test_true_values(self):
        for value in ("sì", "si", "yes", "true", "1", "on"):
            for text in (value, value.upper(), f" \t{value.title()}\n"):
                with self.subTest(text=text):
                    self.assertIs(parse_bool(text), True)
        self.assertIs(parse_bool(" Sì "), True)

    def test_false_values(self):
        for value in ("no", "false", "0", "off"):
            for text in (value, value.upper(), f" \t{value.title()}\n"):
                with self.subTest(text=text):
                    self.assertIs(parse_bool(text), False)
        self.assertIs(parse_bool("OFF"), False)

    def test_unrecognized_values(self):
        for text in ("forse", "", " \t\n", "2", "o n", "true false", "yes!"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    parse_bool(text)
