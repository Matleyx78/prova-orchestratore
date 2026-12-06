import unittest

from src.fizzbuzz import fizzbuzz


class FizzBuzzTest(unittest.TestCase):
    def test_sequence(self) -> None:
        self.assertEqual(
            fizzbuzz(15),
            [
                "1",
                "2",
                "Fizz",
                "4",
                "Buzz",
                "Fizz",
                "7",
                "8",
                "Fizz",
                "Buzz",
                "11",
                "Fizz",
                "13",
                "14",
                "FizzBuzz",
            ],
        )

    def test_values_below_one_return_empty_list(self) -> None:
        self.assertEqual(fizzbuzz(0), [])
        self.assertEqual(fizzbuzz(-1), [])


if __name__ == "__main__":
    unittest.main()
