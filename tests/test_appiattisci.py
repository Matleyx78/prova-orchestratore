"""Tests for flattening nested lists and tuples."""

import sys
import unittest

from src.appiattisci import flatten


class FlattenTest(unittest.TestCase):
    def test_required_example(self) -> None:
        self.assertEqual(flatten([1, [2, (3, [4])], "ab"]), [1, 2, 3, 4, "ab"])

    def test_empty_containers(self) -> None:
        for value in ([], (), [[], ((), []), ()]):
            with self.subTest(value=value):
                self.assertEqual(flatten(value), [])

    def test_tuple_input_and_order(self) -> None:
        self.assertEqual(flatten((1, [2, (3,)], 4, [5])), [1, 2, 3, 4, 5])

    def test_strings_and_bytes_stay_whole(self) -> None:
        self.assertEqual(flatten(["ab", (b"cd", ["", b""])]), ["ab", b"cd", "", b""])

    def test_other_values_stay_whole(self) -> None:
        mapping = {"key": 1}
        values = {2, 3}
        result = flatten([None, [False, 1.5, mapping, values]])
        self.assertEqual(result, [None, False, 1.5, mapping, values])
        self.assertIs(result[3], mapping)
        self.assertIs(result[4], values)

    def test_deep_nesting(self) -> None:
        value = [1]
        for _ in range(sys.getrecursionlimit() + 100):
            value = ([value],)
        self.assertEqual(flatten(value), [1])

    def test_shared_container_and_unchanged_input(self) -> None:
        shared = [1, (2,)]
        value = [shared, shared]
        self.assertEqual(flatten(value), [1, 2, 1, 2])
        self.assertEqual(value, [[1, (2,)], [1, (2,)]])
        self.assertIs(value[0], shared)
        self.assertIs(value[1], shared)


if __name__ == "__main__":
    unittest.main()
