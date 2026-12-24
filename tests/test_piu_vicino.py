"""Tests for the nearest candidate to a point."""

import unittest

from src.piu_vicino import piu_vicino


class PiuVicinoTest(unittest.TestCase):
    def test_required_nearest(self) -> None:
        self.assertEqual(piu_vicino((0, 0), [(3, 4), (1, 1), (2, 0)]), (1, 1))

    def test_required_first_on_a_tie(self) -> None:
        self.assertEqual(piu_vicino((0, 0), [(0, 2), (2, 0)]), (0, 2))

    def test_required_no_candidates(self) -> None:
        with self.assertRaises(ValueError):
            piu_vicino((0, 0), [])

    def test_required_different_number_of_coordinates(self) -> None:
        with self.assertRaises(ValueError):
            piu_vicino((0, 0), [(1, 1, 1)])

    def test_distance_is_measured_from_the_point(self) -> None:
        self.assertEqual(piu_vicino((5, 5), [(0, 0), (6, 5)]), (6, 5))

    def test_returns_the_candidate_itself(self) -> None:
        nearest = [1, 0, 0]
        self.assertIs(piu_vicino((0, 0, 0), [[0, 3, 0], nearest]), nearest)


if __name__ == "__main__":
    unittest.main()
