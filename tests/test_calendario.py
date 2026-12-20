import unittest

from src.calendario import days_in_month, is_leap


class IsLeapTest(unittest.TestCase):
    def test_leap_years(self) -> None:
        self.assertTrue(is_leap(2024))
        self.assertTrue(is_leap(2000))

    def test_common_years(self) -> None:
        self.assertFalse(is_leap(1900))
        self.assertFalse(is_leap(2023))


class DaysInMonthTest(unittest.TestCase):
    def test_february(self) -> None:
        self.assertEqual(days_in_month(2024, 2), 29)
        self.assertEqual(days_in_month(2023, 2), 28)

    def test_thirty_day_month(self) -> None:
        self.assertEqual(days_in_month(2023, 11), 30)

    def test_thirty_one_day_months(self) -> None:
        for month in (1, 3, 5, 7, 8, 10, 12):
            self.assertEqual(days_in_month(2023, month), 31)

    def test_month_out_of_range(self) -> None:
        with self.assertRaises(ValueError):
            days_in_month(2023, 13)
        with self.assertRaises(ValueError):
            days_in_month(2023, 0)


if __name__ == "__main__":
    unittest.main()
