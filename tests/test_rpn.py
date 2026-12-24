"""Tests for reverse Polish notation evaluation."""

import unittest

from src.rpn import valuta_rpn


class ValutaRpnTest(unittest.TestCase):
    def test_composite_expressions(self) -> None:
        self.assertEqual(valuta_rpn("3 4 + 2 *"), 14)
        self.assertEqual(valuta_rpn("5 1 2 + 4 * + 3 -"), 14)

    def test_operand_order_and_negative_integers(self) -> None:
        self.assertEqual(valuta_rpn("2 5 -"), -3)
        self.assertEqual(valuta_rpn("-7"), -7)
        self.assertEqual(valuta_rpn("2 -05 -"), 7)

    def test_repeated_and_surrounding_spaces(self) -> None:
        self.assertEqual(valuta_rpn("  2   3 * "), 6)

    def test_large_integer(self) -> None:
        expression = "1" + "0" * 5000 + " 1 +"
        self.assertEqual(valuta_rpn(expression), 10**5000 + 1)

    def test_invalid_operand_counts(self) -> None:
        for expression in ("", "   ", "+", "1 +", "1 2", "1 2 3 +"):
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                valuta_rpn(expression)

    def test_invalid_tokens(self) -> None:
        for expression in ("2 x *", "1_0", "+2", "٢", "1 2 /", "2\t3 *", "3\n"):
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                valuta_rpn(expression)
