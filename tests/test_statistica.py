import unittest

from src.statistica import mean, median, mode, percentile, variance


class Statistica(unittest.TestCase):
    def test_mean(self):
        self.assertEqual(mean([1, 2, 3]), 2)

    def test_mean_empty(self):
        with self.assertRaises(ValueError):
            mean([])

    def test_median_odd_sorted(self):
        self.assertEqual(median([1, 2, 3]), 2)

    def test_median_unsorted(self):
        self.assertEqual(median([3, 1, 2]), 2)

    def test_median_even(self):
        self.assertEqual(median([4, 1, 3, 2]), 2.5)

    def test_median_empty(self):
        with self.assertRaises(ValueError):
            median([])

    def test_mode(self):
        self.assertEqual(mode([1, 1, 2]), 1)

    def test_mode_tie(self):
        self.assertEqual(mode([2, 1, 2, 1]), 1)

    def test_mode_empty(self):
        with self.assertRaises(ValueError):
            mode([])

    def test_sample_variance(self):
        self.assertAlmostEqual(variance([1, 2, 3, 4]), 5 / 3)

    def test_variance_errors(self):
        for values in ([], [1]):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    variance(values)

    def test_percentile_middle(self):
        self.assertEqual(percentile([1, 2, 3, 4], 50), 2.5)

    def test_percentile_endpoints(self):
        for p, expected in ((0, 1), (100, 4)):
            with self.subTest(p=p):
                self.assertEqual(percentile([4, 1, 3, 2], p), expected)

    def test_percentile_single_value(self):
        for p in (0, 50, 100):
            with self.subTest(p=p):
                self.assertEqual(percentile([7], p), 7)

    def test_percentile_out_of_range(self):
        for p in (-1, 101):
            with self.subTest(p=p):
                with self.assertRaises(ValueError):
                    percentile([1, 2, 3, 4], p)

    def test_percentile_empty(self):
        with self.assertRaises(ValueError):
            percentile([], 50)


if __name__ == "__main__":
    unittest.main()
