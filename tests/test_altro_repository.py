"""The scripts that start a job, for another repository of the machine."""

import json
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Stands in for gh: the arguments and the input go to files, issues get a number.
FAKE_GH = """#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$LOG/args"
case "$*" in
  *--input*) cat > "$LOG/input" ;;
  *--paginate*) ;;
  *title=*) printf '7\\t[X1] title\\n' ;;
esac
"""


class OtherRepositoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.log = pathlib.Path(tmp.name)
        fake = self.log / "gh"
        fake.write_text(FAKE_GH)
        fake.chmod(0o755)

    def run_script(self, *args, **env):
        base = {k: v for k, v in os.environ.items() if k not in ("GITHUB_REPOSITORY", "MACCHINA_REPO", "NUMERI")}
        base.update(env, PATH=f"{self.log}:{os.environ['PATH']}", LOG=str(self.log), GH_TOKEN="x")
        return subprocess.run(["bash", *args], cwd=ROOT, env=base, capture_output=True, text=True)

    def test_dispatch(self):
        for env, repo in (({}, "Matleyx78/prova-orchestratore"),
                          ({"GITHUB_REPOSITORY": "Matleyx78/solid-space-prova"}, "Matleyx78/solid-space-prova")):
            res = self.run_script("scripts/dispatch.sh", "4", "-", "esecuzione", "0", "codex", "why", **env)
            self.assertEqual(res.returncode, 0, res.stderr)
            sent = json.loads((self.log / "input").read_text())["client_payload"]
            self.assertEqual((sent["repo"], sent["issue"]), (repo, 4))
            # The machine is always the same, whatever the repository.
            self.assertIn("repos/Matleyx78/macchina-catena/dispatches", (self.log / "args").read_text())

    def test_numbers_from_another_repository(self):
        folder = "prove/macchina/passo5"
        res = self.run_script("scripts/apri-prove.sh", folder)
        self.assertEqual(res.returncode, 1)
        self.assertIn("non risolto", res.stderr)
        res = self.run_script("scripts/apri-prove.sh", folder, NUMERI="PS2=4 PS3=5")
        self.assertEqual(res.returncode, 0, res.stderr)
        args = (self.log / "args").read_text()
        self.assertIn("**Dipende da:** Matleyx78/solid-space-prova#4, Matleyx78/solid-space-prova#5", args)
        self.assertEqual(self.run_script("scripts/apri-prove.sh", folder, NUMERI="PS2").returncode, 2)


if __name__ == "__main__":
    unittest.main()
