"""Tests of the agent side (dentro.py) and of the stream reading end to end."""

from __future__ import annotations

import io
import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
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

    def test_misura_dei_pacchetti_permessa(self) -> None:
        argv = dentro.claude_argv(self.JOB)
        permessi = argv[argv.index("--allowedTools") + 1].split(",")
        self.assertIn("Bash(scripts/misura_pacchetti.py:*)", permessi)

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


class PuliziaTest(unittest.TestCase):
    ORA = 1_800_000_000.0

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.catene = pathlib.Path(tmp.name)
        patch = mock.patch.object(dentro, "CATENE", self.catene)
        patch.start()
        self.addCleanup(patch.stop)

    def _clone(self, nome: str, ore: float) -> pathlib.Path:
        clone = self.catene / "codex" / nome
        (clone / ".git").mkdir(parents=True)
        (clone / "build" / "ci").mkdir(parents=True)
        (clone / "build" / "ci" / "x.o").write_text("x")
        fetch = clone / ".git" / "FETCH_HEAD"
        fetch.write_text("")
        os.utime(fetch, (self.ORA - ore * 3600,) * 2)
        return clone

    def test_solo_i_cloni_fermi(self) -> None:
        fermo, attivo = self._clone("tg-1", 4.1), self._clone("tg-2", 3.9)
        self.assertEqual(dentro.pulisci("codex", self.ORA), ["tg-1"])
        self.assertFalse((fermo / "build").exists())
        self.assertFalse((fermo / "build-da-togliere").exists())
        self.assertTrue((fermo / ".git").exists())
        self.assertTrue((attivo / "build" / "ci" / "x.o").exists())
        self.assertEqual(dentro.pulisci("codex", self.ORA), [])

    def test_clone_in_preparazione(self) -> None:
        clone = self._clone("tg-1", 9)
        (clone / ".git" / "FETCH_HEAD").unlink()
        self.assertEqual(dentro.pulisci("codex", self.ORA), [])
        self.assertTrue((clone / "build").exists())

    def test_collegamento_mai_seguito(self) -> None:
        clone = self._clone("tg-1", 9)
        fuori = self.catene / "fuori"
        (clone / "build").rename(fuori)
        (clone / "build").symlink_to(fuori)
        self.assertEqual(dentro.pulisci("codex", self.ORA), [])
        self.assertTrue((fuori / "ci" / "x.o").exists())

    def test_pulizia_interrotta(self) -> None:
        clone = self._clone("tg-1", 9)
        (clone / "build").rename(clone / "build-da-togliere")
        dentro.pulisci("codex", self.ORA)
        self.assertFalse((clone / "build-da-togliere").exists())

    def test_build_con_altri_nomi(self) -> None:
        # 02/01/2027: 28 GB in six clones of closed issues, in folders like
        # these, and the disk of the machine under its minimum.
        nomi = ("build-pt26", ".issue-1405", ".git-pt19-scratch/build/ci", "out/linux",
                "third_party/solid-space/build/ci")
        fermo, attivo = self._clone("tg-1", 9), self._clone("tg-2", 1)
        for clone in (fermo, attivo):
            for nome in nomi:
                (clone / nome / "CMakeFiles").mkdir(parents=True)
                (clone / nome / "CMakeCache.txt").write_text("x")
        (fermo / ".git-pt19-scratch" / "nota.md").write_text("x")
        self.assertEqual(dentro.pulisci("codex", self.ORA), ["tg-1"])
        for nome in nomi:
            self.assertFalse((fermo / nome).exists(), nome)
            self.assertTrue((attivo / nome / "CMakeCache.txt").exists(), nome)
        self.assertFalse((fermo / "build-da-togliere").exists())
        self.assertTrue((fermo / ".git-pt19-scratch" / "nota.md").exists())
        self.assertEqual(dentro.pulisci("codex", self.ORA), [])

    def test_sorgenti_e_collegamenti_restano(self) -> None:
        clone = self._clone("tg-1", 9)
        shutil.rmtree(clone / "build")
        fuori = self.catene / "fuori"
        for cartella in (fuori, clone / "prova", clone / "nuovi"):
            cartella.mkdir()
        (fuori / "CMakeCache.txt").write_text("x")
        (clone / "collegamento").symlink_to(fuori)
        # CMake run inside the sources, and the files of an interrupted job.
        for nome in ("prova/CMakeCache.txt", "prova/CMakeLists.txt", "nuovi/x.cpp",
                     "CMakeCache.txt", ".git/CMakeCache.txt"):
            (clone / nome).write_text("x")
        self.assertEqual(dentro.pulisci("codex", self.ORA), [])
        self.assertTrue((fuori / "CMakeCache.txt").exists())
        self.assertTrue((clone / "prova" / "CMakeLists.txt").exists())
        self.assertTrue((clone / "nuovi" / "x.cpp").exists())

    def test_ogni_lavoro_aggiorna_la_data(self) -> None:
        """prepare_clone, with a real git: its fetch is what marks the clone as used."""
        env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@x",
                   GIT_COMMITTER_NAME="x", GIT_COMMITTER_EMAIL="x@x")
        origine = self.catene / "origine"
        clone = self.catene / "codex" / "tg-1"
        for args in (["init", "-q", "-b", "main", str(origine)],
                     ["-C", str(origine), "commit", "-q", "--allow-empty", "-m", "x"],
                     ["clone", "-q", str(origine), str(clone)]):
            subprocess.run(["git", *args], check=True, env=env)
        fetch = clone / ".git" / "FETCH_HEAD"
        self.assertFalse(fetch.exists())
        job = {"agente": "codex", "clone": str(clone), "repo": "a/b", "ramo_principale": "main"}
        dentro.prepare_clone(job, env)
        os.utime(fetch, (1000, 1000))
        dentro.prepare_clone(job, env)
        self.assertGreater(fetch.stat().st_mtime, 1000)

    def test_home_rimaste(self) -> None:
        base, fuori = self.catene / "lavori", self.catene / "fuori"
        dentro.togli_home(base, self.ORA)  # no job has run yet
        for nome, ore in (("vecchia", 4.1), ("in-uso", 3.9)):
            (base / nome / ".claude").mkdir(parents=True)
            os.utime(base / nome, (self.ORA - ore * 3600,) * 2)
        fuori.mkdir()
        os.utime(fuori, (0, 0))
        (base / "collegamento").symlink_to(fuori)
        (base / "rotto").symlink_to(self.catene / "manca")
        dentro.togli_home(base, self.ORA)
        self.assertEqual({p.name for p in base.iterdir()}, {"in-uso", "collegamento", "rotto"})
        self.assertTrue(fuori.exists())

    def test_piu_lunga_di_ogni_lavoro(self) -> None:
        cfg = tomllib.loads((dentro.CODICE / "macchina.toml").read_text(encoding="utf-8"))["limiti"]
        self.assertGreater(dentro.ORE_BUILD * 60, max(cfg["minuti"].values()) + cfg["attesa_github_minuti"])


class RiprendiTest(unittest.TestCase):
    """prepare_clone, with a real git, after an interrupted attempt."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = pathlib.Path(tmp.name).resolve()
        patch = mock.patch.object(dentro, "CATENE", base)
        patch.start()
        self.addCleanup(patch.stop)
        self.env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_AUTHOR_NAME="x", GIT_AUTHOR_EMAIL="x@x",
                        GIT_COMMITTER_NAME="x", GIT_COMMITTER_EMAIL="x@x")
        self.origine, self.clone = base / "origine", base / "claude" / "ss-1"
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.origine)], check=True, env=self.env)
        self._commit(self.origine, "a.txt")
        subprocess.run(["git", "clone", "-q", str(self.origine), str(self.clone)], check=True, env=self.env)
        self._git(self.clone, "switch", "-q", "-c", "claude/x")

    def _git(self, dove: pathlib.Path, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=dove, check=True, env=self.env,
                              capture_output=True, text=True).stdout.strip()

    def _commit(self, dove: pathlib.Path, nome: str) -> None:
        (dove / nome).write_text("x")
        self._git(dove, "add", nome)
        self._git(dove, "commit", "-q", "-m", nome)

    def _prepara(self, ramo: str | None = None, riprendi: bool = True) -> tuple[bool, str]:
        job = {"agente": "claude", "clone": str(self.clone), "repo": "a/b", "ramo_principale": "main",
               "ramo": ramo, "riprendi": riprendi}
        dentro.prepare_clone(job, self.env)
        return bool(job.get("ripreso")), self._git(self.clone, "symbolic-ref", "--short", "HEAD")

    def test_file_non_salvati_restano(self) -> None:
        (self.clone / "nuovo.cpp").write_text("mai aggiunto")
        (self.clone / "pronto.cpp").write_text("aggiunto")
        self._git(self.clone, "add", "pronto.cpp")
        (self.clone / ".git" / "index.lock").write_text("")
        self.assertEqual(self._prepara(), (True, "claude/x"))
        self.assertEqual((self.clone / "nuovo.cpp").read_text(), "mai aggiunto")
        self.assertIn("A  pronto.cpp", self._git(self.clone, "status", "--porcelain"))

    def test_commit_non_pubblicato_resta(self) -> None:
        self._commit(self.clone, "b.txt")
        self._commit(self.origine, "c.txt")  # main goes on meanwhile
        self.assertEqual(self._prepara(), (True, "claude/x"))
        self.assertTrue((self.clone / "b.txt").exists())

    def test_senza_richiesta_o_senza_lavoro_si_riparte_da_main(self) -> None:
        self.assertEqual(self._prepara(), (False, "main"))
        self._git(self.clone, "switch", "-q", "claude/x")
        (self.clone / "nuovo.cpp").write_text("x")
        self.assertEqual(self._prepara(riprendi=False), (False, "main"))
        self.assertFalse((self.clone / "nuovo.cpp").exists())

    def test_con_la_pull_request_vale_il_ramo_pubblicato(self) -> None:
        self._git(self.clone, "push", "-q", "origin", "claude/x")
        (self.clone / "nuovo.cpp").write_text("x")
        self.assertEqual(self._prepara("claude/x"), (True, "claude/x"))
        # Someone else published on the branch: the clone is behind.
        self._git(self.origine, "switch", "-q", "claude/x")
        self._commit(self.origine, "d.txt")
        self.assertEqual(self._prepara("claude/x"), (False, "claude/x"))
        self.assertTrue((self.clone / "d.txt").exists())
        self.assertFalse((self.clone / "nuovo.cpp").exists())


class AmbienteTest(unittest.TestCase):
    def test_ccache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"HOME": tmp}):
            env = dentro.prepare_home("t")
        self.assertEqual(env["CMAKE_CXX_COMPILER_LAUNCHER"], "ccache")
        self.assertEqual(env["CCACHE_NOHASHDIR"], "1")
        # The sandbox of Codex must be able to write where the cache is.
        installa = (dentro.CODICE / "installa").read_text(encoding="utf-8")
        self.assertIn('writable_roots = ["/srv/catene/ccache"]', installa)

    @unittest.skipUnless(shutil.which("ccache") and shutil.which("g++"), "serve ccache")
    def test_cache_comune_ai_due_agenti(self) -> None:
        # Codex adds LC_CTYPE to the environment of its commands.
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            with mock.patch.dict(os.environ, {"HOME": tmp}), mock.patch.object(dentro, "CATENE", base):
                env = dentro.prepare_home("t")
            for agente, altre in (("codex", {"LC_CTYPE": "C.UTF-8"}), ("claude", {})):
                clone = base / agente / "tg-1"
                clone.mkdir(parents=True)
                (clone / "x.cpp").write_text("int f() { return 1; }\n")
                subprocess.run(["ccache", "g++", "-g", "-c", str(clone / "x.cpp"), "-o", "x.o"], cwd=clone,
                               env={**{k: v for k, v in env.items() if k != "LC_CTYPE"}, **altre}, check=True)
            stats = subprocess.run(["ccache", "--print-stats"], env=env, capture_output=True, text=True).stdout
        self.assertIn("cache_miss\t1\n", stats)
        self.assertIn("direct_cache_hit\t1\n", stats)

    def test_risorse(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            (base / "a" / "run.service").mkdir(parents=True)
            (base / "a" / "run.service" / "memory.peak").write_text("7536320512\n")
            (base / "a" / "run.service" / "memory.events").write_text("low 0\nmax 12\noom 3\noom_kill 2\n")
            (base / "cgroup").write_text("0::/a/run.service\n")
            got = dentro.risorse(base, base / "cgroup")
            self.assertEqual(got, {"memoria_mb": 7187, "uccisi_memoria": 2})
            self.assertEqual(dentro.risorse(base, base / "manca"), {})
        let = agenti.Lettura("codex", configurazione.Scelta("m", "high", "t"))
        let.leggi_riga(json.dumps({"type": "macchina.risorse", **got}))
        self.assertEqual((let.memoria_mb, let.uccisi_memoria), (7187, 2))


class AvviaAgenteTest(unittest.TestCase):
    """bin/avvia-agente with fake system commands: only the arguments are checked."""

    def _lancia(self, *args: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            # runuser runs the command that makes the home, in the test folder.
            for nome, testo in (("systemd-run", 'echo systemd-run "$@"'),
                                ("runuser", 'if [ "$4" != sh ]; then echo runuser "$@"; exit; fi\n'
                                            f'shift 3; exec "$1" "$2" "$3" "$4" "{tmp}$5"')):
                finto = pathlib.Path(tmp) / nome
                finto.write_text(f"#!/bin/sh\n{testo}\n")
                finto.chmod(0o755)
            res = subprocess.run(["bash", str(dentro.CODICE / "bin" / "avvia-agente"), *args],
                                 capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                 env=dict(os.environ, PATH=f"{tmp}:/usr/bin:/bin"))
        self.assertEqual(res.returncode, 0, res.stderr)
        return res.stdout

    def test_compilazioni_quante_le_cpu_concesse(self) -> None:
        for cpu, jobs in (("400%", 4), ("250%", 2), ("50%", 1)):
            with self.subTest(cpu=cpu):
                out = self._lancia("codex", cpu, "8G", "7200")
                self.assertIn(f"OMP_NUM_THREADS={jobs} ", out)
                self.assertIn(f"CMAKE_BUILD_PARALLEL_LEVEL={jobs} ", out)
                self.assertIn("OOMPolicy=continue", out)
                self.assertIn(f"CPUQuota={cpu} ", out)

    def test_una_home_per_lavoro(self) -> None:
        # Two sessions of Claude run together: a start must not touch the home
        # of the other one, and each home goes away with its own job.
        case = set()
        for _ in range(2):
            out = self._lancia("claude", "400%", "8G", "7200")
            [casa] = re.findall(r" HOME=(\S+)", out)
            self.assertRegex(casa, r"/home/agente-claude/lavori/\w{8}$")
            self.assertIn(f"-p ExecStopPost=-/usr/bin/rm -rf --one-file-system {casa} ", out)
            case.add(pathlib.Path(casa).name)
        self.assertEqual(len(case), 2)

    def test_pulizia(self) -> None:
        out = self._lancia("claude", "--pulizia")
        self.assertTrue(out.startswith("runuser -u agente-claude -- "), out)
        self.assertTrue(out.strip().endswith("dentro.py claude --pulizia"), out)
        self.assertNotIn("systemd-run", out)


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


    def test_tempo_scaduto(self) -> None:
        """systemd stops everything at the limit: no "macchina.uscita" at the end."""
        with tempfile.TemporaryDirectory() as tmp:
            script = pathlib.Path(tmp) / "finto"
            lav = agenti.Lavoro("codex", "a/b", "/srv/catene/codex/a__b-1", None, "main", "fai",
                                configurazione.Scelta("gpt-6.1-sol", "high", "t"), "uuid-1", 0, "100%", "1G")
            for fine, minuti, atteso in (("", 0, True), ("", 5, False),
                                         ("print('{\"type\": \"macchina.uscita\", \"codice\": 0}')", 0, False)):
                with self.subTest(fine=fine, minuti=minuti):
                    script.write_text(f"import sys\nsys.stdin.read()\n{fine}\n")
                    lav.minuti = minuti
                    let = agenti.avvia(lav, "segreto", comando=str(script), prefisso=(sys.executable,))
                    self.assertEqual(let.scaduto, atteso)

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
