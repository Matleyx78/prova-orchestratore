import unittest

from src.statistica import mean, median, mode, percentile, variance


class Statistica(unittest.TestCase):
    def test_mean(self):
        self.assertEqual(mean([1, 2, 3]), 2)

    def test_median_odd_sorted(self):
        self.assertEqual(median([1, 2, 3]), 2)

    def test_mode(self):
        self.assertEqual(mode([1, 1, 2]), 1)

    def test_variance_errors(self):
        with self.assertRaises(ValueError):
            variance([1])

    def test_percentile_middle(self):
        self.assertEqual(percentile([1, 2, 3, 4], 50), 2.5)


if __name__ == "__main__":
    unittest.main()
