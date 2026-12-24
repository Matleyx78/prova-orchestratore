"""Make the packages of the submodule third_party/solid-space importable.

Import this module before a package of the submodule:

    from src import solid_space  # noqa: F401
    from solid.prodotto import scalare
"""

import pathlib
import sys

PERCORSO = pathlib.Path(__file__).resolve().parent.parent / "third_party" / "solid-space"

if not (PERCORSO / "solid").is_dir():
    raise ImportError(f"{PERCORSO} is empty: run git submodule update --init")
if str(PERCORSO) not in sys.path:
    sys.path.append(str(PERCORSO))
