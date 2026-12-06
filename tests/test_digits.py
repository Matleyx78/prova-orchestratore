import unittest

from src.digits import digit_sum


class DigitSumTest(unittest.TestCase):
    def test_zero(self) -> None:
        self.assertEqual(digit_sum(0), 0)

    def test_positive_integer(self) -> None:
        self.assertEqual(digit_sum(12345), 15)

    def test_negative_integer_uses_absolute_value(self) -> None:
        self.assertEqual(digit_sum(-908), 17)

    def test_rejects_boolean(self) -> None:
        with self.assertRaises(TypeError):
            digit_sum(True)

    def test_rejects_non_integer(self) -> None:
        for value in (12.0, "12", None):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    digit_sum(value)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
