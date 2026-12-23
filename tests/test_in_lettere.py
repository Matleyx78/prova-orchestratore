"""Tests for Italian spellings of integers from zero to ninety-nine."""

import unittest

from src.in_lettere import in_lettere


class InLettereTest(unittest.TestCase):
    def test_all_supported_numbers(self) -> None:
        expected_decades = (
            "zero uno due tre quattro cinque sei sette otto nove",
            "dieci undici dodici tredici quattordici quindici sedici "
            "diciassette diciotto diciannove",
            "venti ventuno ventidue ventitré ventiquattro venticinque "
            "ventisei ventisette ventotto ventinove",
            "trenta trentuno trentadue trentatré trentaquattro trentacinque "
            "trentasei trentasette trentotto trentanove",
            "quaranta quarantuno quarantadue quarantatré quarantaquattro "
            "quarantacinque quarantasei quarantasette quarantotto quarantanove",
            "cinquanta cinquantuno cinquantadue cinquantatré cinquantaquattro "
            "cinquantacinque cinquantasei cinquantasette cinquantotto cinquantanove",
            "sessanta sessantuno sessantadue sessantatré sessantaquattro "
            "sessantacinque sessantasei sessantasette sessantotto sessantanove",
            "settanta settantuno settantadue settantatré settantaquattro "
            "settantacinque settantasei settantasette settantotto settantanove",
            "ottanta ottantuno ottantadue ottantatré ottantaquattro "
            "ottantacinque ottantasei ottantasette ottantotto ottantanove",
            "novanta novantuno novantadue novantatré novantaquattro "
            "novantacinque novantasei novantasette novantotto novantanove",
        )
        expected = " ".join(expected_decades).split()
        self.assertEqual(len(expected), 100)
        for value, spelling in enumerate(expected):
            with self.subTest(value=value):
                self.assertEqual(in_lettere(value), spelling)

    def test_out_of_range(self) -> None:
        for value in (-100, -1, 100, 1000):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    in_lettere(value)


if __name__ == "__main__":
    unittest.main()
