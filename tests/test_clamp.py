import unittest

from src.clamp import clamp


class ClampTests(unittest.TestCase):
    def test_returns_value_inside_interval(self):
        self.assertEqual(clamp(5, 0, 10), 5)

    def test_limits_value_to_low_bound(self):
        self.assertEqual(clamp(-1, 0, 10), 0)

    def test_limits_value_to_high_bound(self):
        self.assertEqual(clamp(11, 0, 10), 10)

    def test_accepts_equal_bounds(self):
        self.assertEqual(clamp(5, 3, 3), 3)

    def test_rejects_reversed_interval(self):
        with self.assertRaises(ValueError):
            clamp(5, 10, 0)


if __name__ == "__main__":
    unittest.main()
