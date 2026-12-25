"""Tests for the distance of a point from the midpoint of a segment."""

import unittest

from src.dal_medio import dal_medio


class DalMedioTest(unittest.TestCase):
    def test_required_distance(self) -> None:
        self.assertEqual(dal_medio((3, 4), (-1, 0), (1, 0)), 5.0)

    def test_required_point_is_the_midpoint(self) -> None:
        self.assertEqual(dal_medio((1, 1), (0, 0), (2, 2)), 0.0)

    def test_required_different_number_of_coordinates(self) -> None:
        with self.assertRaises(ValueError):
            dal_medio((0, 0, 0), (0, 0), (2, 2))
        with self.assertRaises(ValueError):
            dal_medio((0, 0), (0, 0), (1, 1, 1))

    def test_point_with_fewer_coordinates_than_the_segment(self) -> None:
        with self.assertRaises(ValueError):
            dal_medio((0, 0), (0, 0, 0), (2, 2, 2))

    def test_midpoint_away_from_the_origin(self) -> None:
        self.assertEqual(dal_medio([1, 2, 3], [2, 4, 4], [4, 4, 4]), 3.0)

    def test_returns_a_float(self) -> None:
        self.assertIsInstance(dal_medio((1, 1), (0, 0), (2, 2)), float)


if __name__ == "__main__":
    unittest.main()
