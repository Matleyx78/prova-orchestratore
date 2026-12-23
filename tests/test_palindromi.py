import unittest

from src.palindromi import is_palindrome


class IsPalindromeTest(unittest.TestCase):
    def test_sentence_with_spaces_and_case(self):
        self.assertTrue(is_palindrome("I topi non avevano nipoti"))

    def test_not_a_palindrome(self):
        self.assertFalse(is_palindrome("Ciao"))

    def test_empty_string(self):
        self.assertTrue(is_palindrome(""))

    def test_punctuation_is_ignored(self):
        self.assertTrue(is_palindrome("Anna, anna!"))

    def test_accents_count_as_plain_vowels(self):
        self.assertTrue(is_palindrome("àba"))
        self.assertTrue(is_palindrome("Èbe"))
        for accented, plain in zip("àèéìòù", "aeeiou"):
            self.assertTrue(is_palindrome(accented + "x" + plain))

    def test_casefold_expansion_is_compared_letter_by_letter(self):
        # "ß" casefolds to "ss": "ßs" and its uppercase "SSS" both become "sss".
        self.assertTrue(is_palindrome("ßs"))
        self.assertTrue(is_palindrome("SSS"))
        self.assertFalse(is_palindrome("ßa"))

    def test_single_character(self):
        self.assertTrue(is_palindrome("a"))


if __name__ == "__main__":
    unittest.main()
