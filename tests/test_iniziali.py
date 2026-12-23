"""Tests for the initials of a name."""

import unittest

from src.iniziali import iniziali


class InizialiTest(unittest.TestCase):
    def test_required_examples(self) -> None:
        self.assertEqual(iniziali("Mario de Rossi"), "MDR")
        self.assertEqual(iniziali("  ada   lovelace "), "AL")

    def test_empty_string(self) -> None:
        self.assertEqual(iniziali(""), "")

    def test_only_spaces(self) -> None:
        self.assertEqual(iniziali("    "), "")

    def test_single_word(self) -> None:
        self.assertEqual(iniziali("grace"), "G")


if __name__ == "__main__":
    unittest.main()
