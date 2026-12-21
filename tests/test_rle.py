"""Tests for run-length encoding and decoding."""

import unittest

from src.rle import rle_decode, rle_encode


class RleTest(unittest.TestCase):
    def test_encode_examples(self) -> None:
        for text, expected in (
            ("aaab", "3a1b"),
            ("", ""),
            ("a", "1a"),
            ("abbaa", "1a2b2a"),
            ("z" * 12, "12z"),
            ("éé🙂\n\n  ", "2é1🙂2\n2 "),
        ):
            with self.subTest(text=text):
                self.assertEqual(rle_encode(text), expected)

    def test_decode_examples(self) -> None:
        for encoded, expected in (
            ("3a1b", "aaab"),
            ("", ""),
            ("1a", "a"),
            ("12z2a", "z" * 12 + "aa"),
            ("2é1🙂2\n2 ", "éé🙂\n\n  "),
        ):
            with self.subTest(encoded=encoded):
                self.assertEqual(rle_decode(encoded), expected)

    def test_round_trip(self) -> None:
        for text in ("", "zzzzzzzzzzzz", "abbaa", "a" * 100, "é🙂🙂\n"):
            with self.subTest(text=text):
                self.assertEqual(rle_decode(rle_encode(text)), text)

    def test_encode_rejects_digits(self) -> None:
        for text in ("a1", "0", "1a", "a９", "a²", "a١"):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    rle_encode(text)

    def test_decode_rejects_malformed_input(self) -> None:
        for encoded in ("3", "a", "a3", "0a", "2a3", "1ab", "-1a", "1²", "١a"):
            with self.subTest(encoded=encoded):
                with self.assertRaises(ValueError):
                    rle_decode(encoded)


if __name__ == "__main__":
    unittest.main()
