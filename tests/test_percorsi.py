import unittest

from src.percorsi import normalizza


class NormalizzaTest(unittest.TestCase):
    def test_dot_and_parent_components(self):
        self.assertEqual(normalizza("/a/./b/../c/"), "/a/c")

    def test_repeated_separators(self):
        self.assertEqual(normalizza("//x///y"), "/x/y")

    def test_three_dots_are_a_name(self):
        self.assertEqual(normalizza("/a/..."), "/a/...")

    def test_parents_cannot_go_above_root(self):
        for path in ("/../..", "/a/../../b/../../../", "/./../"):
            with self.subTest(path=path):
                self.assertEqual(normalizza(path), "/")

    def test_root(self):
        for path in ("/", "////", "/./", "/a/.."):
            with self.subTest(path=path):
                self.assertEqual(normalizza(path), "/")

    def test_relative_paths_are_rejected(self):
        for path in ("a/b", "", ".", "../a"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    normalizza(path)

    def test_names_are_preserved(self):
        self.assertEqual(normalizza("/ a/.hidden/..name/é/"), "/ a/.hidden/..name/é")

    def test_parent_after_excess_parents(self):
        self.assertEqual(normalizza("/../../a/b/../c"), "/a/c")

    def test_normal_path_is_unchanged(self):
        self.assertEqual(normalizza("/a/b/c"), "/a/b/c")


if __name__ == "__main__":
    unittest.main()
