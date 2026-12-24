"""Tests for scripts/dipendenze.py, on a fake GitHub (G19)."""

import contextlib
import io
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

import dipendenze as d  # noqa: E402

HOME, SS = d.HOME, d.SS_REPO
OLD, NEW = "a" * 40, "b" * 40


class FakeGitHub:
    """main of the submodule repository is OLD, then NEW (merge of pull 2, closes 1)."""

    def __init__(self):
        self.issues = {(SS, 1): {"number": 1, "state": "closed", "body": "", "labels": []}}
        self.pulls = {(SS, 2): {"number": 2, "body": "Closes #1", "merged_at": "2026-12-24T10:00:00Z",
                                "merge_commit_sha": NEW, "base": {"ref": "main"}}}
        self.mentions = {1: [2]}
        self.comments = {}
        self.writes = []
        self.order = [OLD, NEW, "main"]

    def add(self, number, body, labels=("agente:codex", "pacchetto")):
        self.issues[(HOME, number)] = {"number": number, "state": "open", "body": body,
                                       "labels": [{"name": l} for l in labels]}

    def call(self, method, path, body=None):
        parts = path.split("/")
        repo, kind = "/".join(parts[1:3]), parts[3]
        if method == "PATCH":
            self.writes.append(int(parts[4]))
            self.issues[(repo, int(parts[4]))].update(body)
            return None
        if kind == "compare":
            base, head = parts[4].split("...")
            if base not in self.order or head not in self.order:
                raise d.Failure("404")
            if {base, head} == {NEW, "main"} or base == head:
                return {"status": "identical"}
            return {"status": "ahead" if self.order.index(head) > self.order.index(base) else "behind"}
        table = self.pulls if kind == "pulls" else self.issues
        if (repo, int(parts[4])) not in table:
            raise d.Failure("404")
        return dict(table[(repo, int(parts[4]))])

    def pages(self, path):
        parts = path.split("?")[0].split("/")
        if parts[-1] == "timeline":
            return [{"event": "cross-referenced", "source": {"issue": {
                "number": n, "pull_request": {"merged_at": self.pulls[(SS, n)]["merged_at"]},
                "repository": {"full_name": SS}}}} for n in self.mentions.get(int(parts[4]), [])]
        if parts[-1] == "comments":
            return self.comments.get(int(parts[4]), [])
        return [dict(v) for (repo, _), v in self.issues.items() if repo == HOME and v["state"] == "open"]


DEPS = f"Testo.\n\n**Dipende da:** {SS}#1\n\nAltro."
LINE = f"{d.LINE} {NEW} (chiude {SS}#1 con la pull request {SS}#2)"


class DipendenzeTest(unittest.TestCase):
    def setUp(self):
        self.gh = FakeGitHub()

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = d.main(list(args), self.gh)
        return code, out.getvalue().strip()

    def test_ready_table(self):
        self.gh.add(10, DEPS)
        code, text = self.run_main("--pronta", "10")
        self.assertEqual(code, 1)
        self.assertIn("manca la riga", text)
        self.gh.add(10, DEPS + "\n" + LINE)
        self.assertEqual(self.run_main("--pronta", "10"), (0, ""))
        self.gh.issues[(SS, 1)]["state"] = "open"  # open again: waits even with the line
        self.assertIn("ancora aperta", self.run_main("--pronta", "10")[1])

    def test_closed_without_a_merge_does_not_wait(self):
        self.gh.mentions = {}
        self.gh.add(10, DEPS)
        self.assertEqual(self.run_main("--pronta", "10")[0], 0)
        self.gh.mentions = {1: [2]}
        self.gh.pulls[(SS, 2)]["body"] = "Vedi #1"  # mentions, does not close
        self.assertEqual(self.run_main("--pronta", "10")[0], 0)

    def test_no_dependencies_and_notes_in_brackets(self):
        self.gh.add(10, "Nessuna dipendenza, come #1.")
        self.assertEqual(self.run_main("--pronta", "10")[0], 0)
        self.assertEqual(d.refs(f"**Dipende da:** {SS}#1 (era #9), #7", HOME), [(SS, 1), (HOME, 7)])

    def test_read_failure_is_not_ready(self):
        self.gh.add(10, f"**Dipende da:** {SS}#99")
        self.assertEqual(self.run_main("--pronta", "10")[0], 2)

    def test_line_is_written_once_and_never_changed(self):
        self.gh.add(10, DEPS)
        self.gh.add(11, DEPS + f"\n{d.LINE} {OLD}")
        self.assertEqual(self.run_main("--sottomodulo")[0], 0)
        self.assertEqual(self.gh.writes, [])
        self.assertEqual(self.run_main("--sottomodulo", "--applica")[0], 0)
        self.run_main("--sottomodulo", "--applica")
        self.assertEqual(self.gh.writes, [10])
        self.assertIn(f"**Dipende da:** {SS}#1\n{LINE}\n\nAltro.", self.gh.issues[(HOME, 10)]["body"])

    def test_line_waits_for_an_open_dependency(self):
        self.gh.issues[(SS, 1)]["state"] = "open"
        self.gh.add(10, DEPS)
        self.run_main("--sottomodulo", "--applica")
        self.assertEqual(self.gh.writes, [])

    def test_pointer(self):
        self.gh.add(10, DEPS + "\n" + LINE)
        self.gh.pulls[(HOME, 20)] = {"number": 20, "body": "Closes #10"}
        self.assertEqual(self.run_main("--controlla-puntatore", NEW, "--pr", "20")[0], 0)
        self.assertIn("does not contain", self.run_main("--controlla-puntatore", OLD, "--pr", "20")[1])
        self.assertEqual(self.run_main("--controlla-puntatore", "c" * 40, "--pr", "20")[0], 1)
        self.gh.add(10, DEPS)
        self.assertIn("has no line", self.run_main("--controlla-puntatore", NEW, "--pr", "20")[1])

    def test_free_issues(self):
        ready = DEPS + "\n" + LINE
        self.gh.add(10, ready)
        self.gh.add(11, DEPS)                                       # no line yet
        self.gh.add(12, "Senza dipendenze.")                        # started by hand only
        self.gh.add(13, ready, ("agente:claude", "decisione"))      # waits for the owner
        self.gh.add(14, ready)                                      # queued by the machine
        self.gh.comments[14] = [{"user": {"login": "Matleyx78"}, "body": "<!-- catena v1: id=14 -->"}]
        self.gh.add(15, ready)                                      # has a pull request
        self.gh.issues[(HOME, 20)] = {"number": 20, "state": "open", "body": "Closes #15", "labels": [],
                                      "pull_request": {}}
        self.gh.add(16, ready)                                      # a stranger's comment does not count
        self.gh.comments[16] = [{"user": {"login": "altro"}, "body": "Presa in carico"}]
        self.assertEqual(self.run_main("--liberate"), (0, "10\n16"))


if __name__ == "__main__":
    unittest.main()
