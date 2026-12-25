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


class CompilaTest(unittest.TestCase):
    VERDE = "...\n100% tests passed, 0 tests failed out of 3034\n\nTotal Test time (real) = 206.63 sec\n"
    ROSSO = "...\n99% tests passed, 1 tests failed out of 3034\n"

    def test_ctest(self) -> None:
        self.assertEqual(sonde.test_passati(self.VERDE), 3034)
        self.assertEqual(sonde.test_passati(self.ROSSO), 0)
        self.assertEqual(sonde.test_passati(""), 0)

    def test_giudizio(self) -> None:
        verdi = {"test": self.VERDE, "verifica": self.VERDE}
        self.assertEqual(sonde.giudica_compila(verdi, 0, 520, 0, 0), [])
        self.assertEqual(sonde.giudica_compila(verdi, 500, 20, 0, 0, cache_piena=True), [])
        # 25/12/2026: "ok", but Claude had compiled again what Codex had just compiled.
        [got] = sonde.giudica_compila(verdi, 2, 526, 0, 0, cache_piena=True)
        self.assertTrue(got.startswith("ccache non comune"), got)
        for registri, usati, uccisi, uscita, atteso in (
                ({"test": self.ROSSO, "verifica": self.VERDE}, 520, 0, 0, "test: "),
                ({"test": self.VERDE}, 520, 0, 0, "verifica: "),
                (verdi, 0, 0, 0, "ccache"),
                (verdi, 520, 2, 0, "2 processi"),
                (verdi, 520, None, 0, "memoria"),
                (verdi, 520, 0, 1, "uscita 1")):
            with self.subTest(atteso=atteso):
                got = sonde.giudica_compila(registri, 0, usati, uccisi, uscita)
                self.assertEqual(len(got), 1)
                self.assertTrue(got[0].startswith(atteso), got)

    def test_solo_a_nome(self) -> None:
        """The long probes never run with the others."""
        tutte = (_PATH.parent / "tutte.sh").read_text(encoding="utf-8")
        for nome in sonde.SOLO_A_NOME:
            self.assertIn(nome, sonde.PROBES)
            self.assertNotIn(nome, tutte)


if __name__ == "__main__":
    unittest.main()
