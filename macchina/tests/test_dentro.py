"""Tests of the agent side (dentro.py) and of the stream reading end to end."""

from __future__ import annotations

import io
import json
import os
import pathlib
import stat
import sys
import tempfile
import unittest
from unittest import mock

from supervisore import agenti, configurazione, dentro


class RegistroTest(unittest.TestCase):
    def test_codex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            day = home / "sessions" / "2026" / "12" / "20"
            day.mkdir(parents=True)
            (day / "rollout-2026-12-20T00-00-00-th123.jsonl").write_text("\n".join([
                json.dumps({"type": "session_meta", "payload": {"model": "ignored"}}),
                json.dumps({"type": "turn_context", "payload": {"model": "gpt-6.1-sol", "effort": "high"}}),
                json.dumps({"type": "turn_context", "payload": {"model": "gpt-6.1-sol", "effort": "high"}}),
            ]))
            with mock.patch.object(dentro, "CODEX_HOME", home):
                got = dentro.read_log("codex", "th123")
        self.assertTrue(got["letto"])
        self.assertEqual(got["modelli"], ["gpt-6.1-sol"])
        self.assertEqual(got["impegni"], ["high"])

    def test_claude(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = pathlib.Path(tmp) / ".claude" / "projects" / "-srv-catene-x"
            proj.mkdir(parents=True)
            (proj / "s-1.jsonl").write_text(json.dumps(
                {"type": "assistant", "message": {"model": "claude-opus-5-5"}, "params": {"effort": "high"}}))
            with mock.patch.dict(os.environ, {"HOME": tmp}):
                got = dentro.read_log("claude", "s-1")
        self.assertEqual(got["modelli"], ["claude-opus-5-5"])
        self.assertEqual(got["impegni"], ["high"])

    def test_claude_errore_sintetico(self) -> None:
        """Claude's own error messages carry the model "<synthetic>": not a model used (F0 probe)."""
        with tempfile.TemporaryDirectory() as tmp:
            proj = pathlib.Path(tmp) / ".claude" / "projects" / "-srv-catene-x"
            proj.mkdir(parents=True)
            (proj / "s-2.jsonl").write_text("\n".join([
                json.dumps({"type": "assistant", "message": {"model": "claude-inesistente-9"}, "params": {"effort": "medium"}}),
                json.dumps({"type": "assistant", "message": {"model": "<synthetic>"}}),
            ]))
            with mock.patch.dict(os.environ, {"HOME": tmp}):
                got = dentro.read_log("claude", "s-2")
        self.assertEqual(got["modelli"], ["claude-inesistente-9"])

    def test_nessun_registro(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(dentro, "CODEX_HOME", pathlib.Path(tmp)):
            self.assertFalse(dentro.read_log("codex", "zzz")["letto"])


class ArgvTest(unittest.TestCase):
    JOB = {"agente": "claude", "modello": "claude-opus-5-5", "impegno": "high",
           "sessione": "0f0e0d0c-0000-4000-8000-000000000000"}

    def test_claude(self) -> None:
        argv = dentro.claude_argv(self.JOB)
        for flag in ("--setting-sources", "--permission-mode", "--json-schema", "--verbose", "--session-id"):
            self.assertIn(flag, argv)
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "user")
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "dontAsk")
        self.assertNotIn("--fallback-model", argv)
        self.assertNotIn("--bare", argv)

    def test_codex_profilo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            (home / "catena-high.config.toml").write_text("")
            with mock.patch.object(dentro, "CODEX_HOME", home):
                argv = dentro.codex_argv(dict(self.JOB, agente="codex", modello="gpt-6.1-sol"), pathlib.Path("/srv/catene/x"))
        self.assertEqual(argv[:4], ["codex", "exec", "-m", "gpt-6.1-sol"])
        self.assertEqual(argv[argv.index("-p") + 1], "catena-high")
        self.assertNotIn("-c", argv)
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", argv)


class AvviaTest(unittest.TestCase):
    def test_flusso(self) -> None:
        """agenti.avvia with a fake wrapper: token on stdin, never in argv."""
        with tempfile.TemporaryDirectory() as tmp:
            script = pathlib.Path(tmp) / "finto"
            script.write_text(
                "#!/usr/bin/env python3\n"
                "import sys, json\n"
                "tok = sys.stdin.readline().strip()\n"
                "job = json.loads(sys.stdin.readline())\n"
                "assert tok == 'segreto' and 'segreto' not in ' '.join(sys.argv)\n"
                "print(json.dumps({'type': 'thread.started', 'thread_id': 't1'}))\n"
                "print(json.dumps({'type': 'item.completed', 'item': {'type': 'agent_message', 'text': json.dumps({'stato': 'finito', 'pr': 3})}}))\n"
                "print(json.dumps({'type': 'macchina.registro', 'letto': True, 'modelli': [job['modello']], 'impegni': [job['impegno']]}))\n"
                "print(json.dumps({'type': 'macchina.uscita', 'codice': 0}))\n")
            script.chmod(script.stat().st_mode | stat.S_IEXEC)
            lav = agenti.Lavoro("codex", "a/b", "/srv/catene/codex/a__b-1", None, "main", "fai",
                                configurazione.Scelta("gpt-6.1-sol", "high", "t"), "uuid-1", 5, "100%", "1G")
            let = agenti.avvia(lav, "segreto", comando=str(script), prefisso=(sys.executable,))
        self.assertEqual(let.esito, {"stato": "finito", "pr": 3})
        self.assertTrue(let.modello_ok())
        self.assertTrue(let.impegno_ok())
        self.assertEqual(let.uscita, 0)


    def test_registro_senza_segreti(self) -> None:
        """The session log is readable by the group osservatori: no token in it."""
        tok = "token-del-lavoro-1234"
        pat = "github_pat_" + "A1b2C3d4" * 4
        with tempfile.TemporaryDirectory() as tmp:
            script = pathlib.Path(tmp) / "finto"
            script.write_text(
                "#!/usr/bin/env python3\n"
                "import sys, json\n"
                "tok = sys.stdin.readline().strip()\n"
                "sys.stdin.readline()\n"
                f"print(json.dumps({{'type': 'item.completed', 'item': {{'type': 'command_execution', "
                f"'aggregated_output': 'GH_TOKEN=' + tok + ' altro={pat}'}}}}))\n"
                "print(json.dumps({'type': 'macchina.uscita', 'codice': 0}))\n")
            script.chmod(script.stat().st_mode | stat.S_IEXEC)
            lav = agenti.Lavoro("codex", "a/b", "/srv/catene/codex/a__b-1", None, "main", "fai",
                                configurazione.Scelta("gpt-6.1-sol", "high", "t"), "uuid-1", 5, "100%", "1G")
            registro = io.StringIO()
            agenti.avvia(lav, tok, registro, comando=str(script), prefisso=(sys.executable,))
        testo = registro.getvalue()
        self.assertNotIn(tok, testo)
        self.assertNotIn(pat, testo)
        self.assertIn("GH_TOKEN=" + agenti.OSCURATO, testo)


class ModelloSinteticoTest(unittest.TestCase):
    def test_sintetico_non_e_un_modello_diverso(self) -> None:
        let = agenti.Lettura("claude", configurazione.Scelta("claude-opus-5-5", "high", "t"))
        let.modelli_registro = {"claude-opus-5-5", "<synthetic>"}
        self.assertTrue(let.modello_ok())
        let.modelli_registro = {"<synthetic>"}
        self.assertIsNone(let.modello_ok())


class OscuraTest(unittest.TestCase):
    def test_forme_note(self) -> None:
        for segreto in ("ghp_" + "a" * 36, "gho_" + "Z9" * 18, "github_pat_11ABC_" + "x" * 40,
                        "sk-ant-oat01-" + "q" * 40, "sk-proj-" + "w" * 30,
                        "eyJhbGciOiJ.eyJzdWIiOiIxMjM0.SflKxwRJSMeKKF2QT4"):
            with self.subTest(segreto=segreto[:12]):
                got = agenti.oscura(f'{{"x": "a {segreto} b"}}')
                self.assertNotIn(segreto, got)
                self.assertEqual(got, f'{{"x": "a {agenti.OSCURATO} b"}}')

    def test_testo_normale_intatto(self) -> None:
        line = '{"type": "turn_context", "model": "gpt-6.1-sol", "sha": "68178ea1b2c3"}'
        self.assertEqual(agenti.oscura(line, ("",)), line)
        self.assertEqual(agenti.oscura("corto abc", ("abc",)), "corto abc")


if __name__ == "__main__":
    unittest.main()
