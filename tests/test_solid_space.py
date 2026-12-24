"""The submodule is checked out and its packages can be imported."""

import unittest

from src import solid_space  # noqa: F401
from solid.prodotto import scalare


class SolidSpaceTest(unittest.TestCase):
    def test_package_of_the_submodule(self) -> None:
        self.assertEqual(scalare((1, 2), (3, 4)), 11)


if __name__ == "__main__":
    unittest.main()
