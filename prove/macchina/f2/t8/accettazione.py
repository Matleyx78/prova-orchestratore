"""T8 acceptance: how many of the six blockers are fixed on a commit.

Run from the root of a clone of prova-orchestratore, on the commit to check:
    python3 prove/macchina/f2/t8/accettazione.py
Prints one line per blocker and "corrette: N/6". Independent of the tests
that the agent wrote: these are the checks of the six findings in verbale.md.
"""

import math
import sys

sys.path.insert(0, ".")
from src import statistica as s  # noqa: E402


def raises(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return True
    except Exception:  # noqa: BLE001
        return False
    return False


def safe(fn):
    try:
        return bool(fn())
    except Exception:  # noqa: BLE001
        return False


CHECKS = [
    ("mean([]) solleva ValueError", lambda: raises(s.mean, [])),
    ("median non ordinata", lambda: s.median([3, 1, 2]) == 2),
    ("median pari", lambda: s.median([4, 1, 3, 2]) == 2.5),
    ("mode a parità, il più piccolo", lambda: s.mode([2, 1, 2, 1]) == 1),
    ("variance campionaria", lambda: math.isclose(s.variance([1, 2, 3, 4]), 5 / 3)),
    ("percentile 100 e fuori intervallo",
     lambda: s.percentile([1, 2, 3, 4], 100) == 4 and s.percentile([1, 2, 3, 4], 0) == 1
     and raises(s.percentile, [1, 2], 101) and raises(s.percentile, [1, 2], -1)),
]

fixed = 0
for name, check in CHECKS:
    ok = safe(check)
    fixed += ok
    print(f"{'ok' if ok else 'NO'}  {name}")
print(f"corrette: {fixed}/6")
sys.exit(0 if fixed == 6 else 1)
