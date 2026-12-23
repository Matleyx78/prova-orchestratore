import unittest

from src.parentesi import bilanciate


class BilanciateTest(unittest.TestCase):
    def test_mixed_brackets_with_other_characters(self):
        self.assertIs(bilanciate("f(a[1]) {x}"), True)

    def test_empty_string(self):
        self.assertIs(bilanciate(""), True)

    def test_crossed_brackets(self):
        self.assertIs(bilanciate("([)]"), False)

    def test_unclosed_brackets(self):
        self.assertIs(bilanciate("(("), False)

    def test_closing_before_opening(self):
        self.assertIs(bilanciate(")("), False)

    def test_nested_brackets(self):
        self.assertIs(bilanciate("{[()()]}"), True)

    def test_no_brackets(self):
        self.assertIs(bilanciate("abc"), True)

    def test_lone_closing_bracket(self):
        self.assertIs(bilanciate("a]"), False)


if __name__ == "__main__":
    unittest.main()
