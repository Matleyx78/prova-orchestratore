import unittest

from src.leap import is_leap_year


class IsLeapYearTest(unittest.TestCase):
    def test_year_divisible_by_four_is_leap(self) -> None:
        self.assertTrue(is_leap_year(2024))

    def test_year_not_divisible_by_four_is_not_leap(self) -> None:
        self.assertFalse(is_leap_year(2023))

    def test_century_year_is_not_leap(self) -> None:
        self.assertFalse(is_leap_year(1900))

    def test_century_year_divisible_by_four_hundred_is_leap(self) -> None:
        self.assertTrue(is_leap_year(2000))

    def test_year_less_than_one_raises_value_error(self) -> None:
        for year in (0, -1):
            with self.subTest(year=year):
                with self.assertRaises(ValueError):
                    is_leap_year(year)


if __name__ == "__main__":
    unittest.main()
