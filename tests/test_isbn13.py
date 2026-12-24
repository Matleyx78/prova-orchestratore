"""Tests for ISBN-13 validation."""

import unittest

from src.isbn13 import isbn13_valido


class Isbn13ValidoTest(unittest.TestCase):
    def assert_all(self, expected: bool, texts: tuple[object, ...]) -> None:
        for text in texts:
            with self.subTest(text=text):
                self.assertIs(isbn13_valido(text), expected)

    def test_required_valid_codes(self) -> None:
        self.assert_all(
            True, ("9780306406157", "978-0-306-40615-7", "978 0 306 40615 7")
        )

    def test_required_wrong_check_digit(self) -> None:
        self.assertIs(isbn13_valido("9780306406158"), False)

    def test_required_malformed_codes(self) -> None:
        self.assert_all(False, ("978030640615", "978030640615X", ""))

    def test_required_non_ascii_digit(self) -> None:
        # ARABIC-INDIC DIGIT SEVEN: int() would accept it as 7.
        self.assertIs(isbn13_valido("978030640615\u0667"), False)

    def test_superscript_digit_does_not_raise(self) -> None:
        # str.isdigit() accepts it, int() does not.
        self.assertIs(isbn13_valido("978030640615\u00b2"), False)

    def test_length_is_checked_even_when_the_sum_is_right(self) -> None:
        self.assert_all(False, ("0" * 12, "0" * 14, "97803064061570"))

    def test_only_spaces_and_hyphens_are_ignored(self) -> None:
        self.assertIs(isbn13_valido(" -978--0306  406157- "), True)
        self.assert_all(
            False,
            (
                " - ",
                "978.0306406157",
                "9780306406157\n",
                "978\t0306406157",
                "978\u20130306406157",
                "978\u00a00306406157",
            ),
        )

    def test_weights_start_with_one_on_the_first_digit(self) -> None:
        # 1 * 1 + 3 * 3 = 10; the other way round, 3 * 1 + 1 * 3 = 6.
        self.assertIs(isbn13_valido("13" + "0" * 11), True)
        self.assertIs(isbn13_valido("31" + "0" * 11), False)

    def test_prefix_is_not_checked(self) -> None:
        self.assertIs(isbn13_valido("0" * 13), True)

    def test_non_string_arguments_do_not_raise(self) -> None:
        self.assert_all(
            False,
            (None, 9780306406157, b"9780306406157", list("9780306406157")),
        )


if __name__ == "__main__":
    unittest.main()
