import unittest

from src.moda import moda


class ModaTest(unittest.TestCase):
    def test_most_frequent_value(self):
        self.assertEqual(moda([1, 2, 2, 3]), 2)

    def test_single_value(self):
        self.assertEqual(moda([5]), 5)

    def test_tie_returns_smallest_value(self):
        self.assertEqual(moda([2, 1, 1, 2]), 1)

    def test_empty_list_raises(self):
        with self.assertRaises(ValueError):
            moda([])

    def test_input_is_not_modified(self):
        valori = [3, 1, 2, 2]
        moda(valori)
        self.assertEqual(valori, [3, 1, 2, 2])


if __name__ == "__main__":
    unittest.main()
