"""Tests of the pure helpers of the F0 probes (sonde/sonde.py)."""

from __future__ import annotations

import importlib.util
import pathlib
import unittest

_PATH = pathlib.Path(__file__).resolve().parent.parent / "sonde" / "sonde.py"
_SPEC = importlib.util.spec_from_file_location("sonde_macchina", _PATH)
sonde = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(sonde)  # type: ignore[union-attr]


class RigaVersioneTest(unittest.TestCase):
    def test_clang_tidy(self) -> None:
        out = "Ubuntu LLVM version 18.1.3\n  Optimized build.\n"
        self.assertEqual(sonde.riga_versione(out, "clang-tidy-18"), "Ubuntu LLVM version 18.1.3")

    def test_senza_parola_version(self) -> None:
        self.assertEqual(sonde.riga_versione("2.1.353 (Claude Code)\n", "claude"), "2.1.353 (Claude Code)")

    def test_vuoto(self) -> None:
        self.assertEqual(sonde.riga_versione("", "clang-tidy-18"), "clang-tidy-18 ?")


class OsservatoriTest(unittest.TestCase):
    def test_token_mai_fra_le_letture(self) -> None:
        """The paths the group must read never include a token of the machine."""
        for path in sonde.OSSERVATORI_LEGGE:
            self.assertNotIn("github-", path)
            self.assertNotIn("token", path)
            self.assertFalse(path.startswith("/var/lib/agente-"))
        self.assertIn("/etc/macchina/github-supervisore", sonde.OSSERVATORI_NO)


if __name__ == "__main__":
    unittest.main()
