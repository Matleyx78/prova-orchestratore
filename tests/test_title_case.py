import unittest

from src.title_case import title_case


class TitleCaseTest(unittest.TestCase):
    def test_normalizes_each_word(self) -> None:
        self.assertEqual(title_case("hELLo wORLD"), "Hello World")

    def test_preserves_single_spaces(self) -> None:
        self.assertEqual(title_case("one TWO three"), "One Two Three")

    def test_empty_text(self) -> None:
        self.assertEqual(title_case(""), "")


if __name__ == "__main__":
    unittest.main()
