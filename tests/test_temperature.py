"""Tests for Celsius/Fahrenheit temperature conversion."""

import unittest

from src.temperature import c_to_f, f_to_c


class TemperatureTests(unittest.TestCase):
    def test_reference_values(self):
        self.assertEqual(c_to_f(100), 212)
        self.assertEqual(f_to_c(32), 0)

    def test_more_values(self):
        self.assertEqual(c_to_f(0), 32)
        self.assertEqual(c_to_f(-40), -40)
        self.assertEqual(f_to_c(212), 100)
        self.assertEqual(f_to_c(-40), -40)

    def test_round_trip(self):
        for c in (-273.15, -10, 0, 36.6, 100):
            with self.subTest(c=c):
                self.assertAlmostEqual(f_to_c(c_to_f(c)), c)

    def test_absolute_zero_is_allowed(self):
        self.assertAlmostEqual(c_to_f(-273.15), -459.67)
        self.assertAlmostEqual(f_to_c(-459.67), -273.15)

    def test_below_absolute_zero_raises(self):
        with self.assertRaises(ValueError):
            c_to_f(-300)
        with self.assertRaises(ValueError):
            c_to_f(-273.16)
        with self.assertRaises(ValueError):
            f_to_c(-459.68)
        with self.assertRaises(ValueError):
            f_to_c(-500)


if __name__ == "__main__":
    unittest.main()
