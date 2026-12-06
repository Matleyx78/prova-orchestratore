import unittest

from src.mean import mean


class MeanTest(unittest.TestCase):
    def test_integer_values(self):
        self.assertEqual(mean([1, 2, 6]), 3)

    def test_fractional_result(self):
        self.assertEqual(mean([1, 2]), 1.5)

    def test_float_values(self):
        self.assertAlmostEqual(mean([0.1, 0.2, 0.3]), 0.2)

    def test_negative_and_mixed_values(self):
        self.assertEqual(mean([-6, -2]), -4)
        self.assertEqual(mean([-3, 0, 6]), 1)

    def test_single_value(self):
        self.assertEqual(mean([7]), 7)
        self.assertEqual(mean([0]), 0)

    def test_other_sequence_types(self):
        self.assertEqual(mean((2, 4, 6)), 4)
        self.assertEqual(mean(range(5)), 2)

    def test_empty_sequence_raises(self):
        for values in ([], (), range(0)):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    mean(values)


if __name__ == "__main__":
    unittest.main()
