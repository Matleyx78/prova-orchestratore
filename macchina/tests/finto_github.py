"""In-memory GitHub for the tests of the supervisor."""

from __future__ import annotations

import itertools
import re
import urllib.error
from typing import Any

from supervisore.github import ErroreGitHub


class FintoGitHub:
    def __init__(self, autore: str = "Matleyx78"):
        self.autore = autore
        self.issues: dict[tuple[str, int], dict] = {}
        self.comments: dict[tuple[str, int], list] = {}
        self.checks: dict[tuple[str, str], list] = {}
        self.jobs: dict[int, list] = {}  # run id -> jobs of its latest attempt
        self.eventi: list[tuple[str, str, dict]] = []
        self.rilanci: list[int] = []
        self.richieste = 0
        self.non_modificate = 0
        # Requests still to fail as if the network were down (G6).
        self.giu = 0
        self._ids = itertools.count(1)
        self._clock = itertools.count(1)

    # Setup helpers.

    def now(self) -> str:
        n = next(self._clock)
        return f"2026-12-20T{n // 3600 % 24:02d}:{n // 60 % 60:02d}:{n % 60:02d}Z"

    def nuova_issue(self, repo: str, n: int, labels: list[str], title: str = "issue") -> dict:
        item = {"number": n, "title": title, "labels": [{"name": l} for l in labels],
                "state": "open", "body": "", "comments": 0, "updated_at": self.now()}
        self.issues[(repo, n)] = item
        return item

    def nuova_pr(self, repo: str, n: int, issue: int, sha: str, ref: str = "ramo") -> dict:
        item = {"number": n, "title": f"PR {n}", "labels": [], "state": "open",
                "body": f"Closes #{issue}", "head": {"sha": sha, "ref": ref},
                "pull_request": {}, "base": {"ref": "main"}, "created_at": self.now(), "updated_at": self.now(), "mergeable_state": "clean"}
        self.issues[(repo, n)] = item
        return item

    def push(self, repo: str, pr: int, sha: str) -> None:
        self.issues[(repo, pr)]["head"]["sha"] = sha

    def commento_di(self, repo: str, n: int, body: str, login: str | None = None) -> dict:
        c = {"id": next(self._ids), "body": body, "user": {"login": login or self.autore},
             "created_at": self.now()}
        self.comments.setdefault((repo, n), []).append(c)
        if (repo, n) in self.issues:
            # As on GitHub: a comment in the pull request does not touch the issue.
            self.issues[(repo, n)]["updated_at"] = c["created_at"]
            self.issues[(repo, n)]["comments"] = len(self.comments[(repo, n)])
        return c

    def controlli(self, repo: str, sha: str, *runs: tuple[str, str, str]) -> None:
        self.checks[(repo, sha)] = [
            {"id": next(self._ids), "name": name, "status": status, "conclusion": concl,
             "details_url": f"https://github.com/{repo}/actions/runs/77/job/1"}
            for name, status, concl in runs]

    def etichette_di(self, repo: str, n: int) -> set:
        return {l["name"] for l in self.issues[(repo, n)]["labels"]}

    def _rete(self) -> None:
        if self.giu:
            self.giu -= 1
            raise urllib.error.URLError("timed out")

    # The interface used by the supervisor.

    def call(self, method: str, path: str, body: Any = None) -> Any:
        self.richieste += 1
        self._rete()
        m = re.match(r"/repos/([^/]+/[^/]+)/(issues|pulls)/(\d+)$", path)
        if m and method == "GET":
            item = self.issues.get((m.group(1), int(m.group(3))))
            if item is None or (m.group(2) == "pulls" and "head" not in item):
                raise ErroreGitHub(404, "not found", path)
            return item
        m = re.match(r"/repos/([^/]+/[^/]+)/issues$", path)
        if m and method == "POST":
            n = 1 + max([k[1] for k in self.issues if k[0] == m.group(1)] or [0])
            item = self.nuova_issue(m.group(1), n, body.get("labels", []), body["title"])
            item["body"] = body.get("body", "")
            return item
        m = re.match(r"/repos/([^/]+/[^/]+)/issues/(\d+)$", path)
        if m and method == "PATCH":
            item = self.issues[(m.group(1), int(m.group(2)))]
            item.update(body)
            self.modifiche = getattr(self, "modifiche", 0) + 1
            return item
        m = re.match(r"/repos/([^/]+/[^/]+)/actions/runs\?status=(\w+)", path)
        if m:
            return {"total_count": self.runner.get(m.group(2), 0) if hasattr(self, "runner") else 0}
        m = re.match(r"/repos/([^/]+/[^/]+)/issues/(\d+)/labels$", path)
        if m:
            item = self.issues[(m.group(1), int(m.group(2)))]
            if method == "POST":
                for name in body["labels"]:
                    if name not in {l["name"] for l in item["labels"]}:
                        item["labels"].append({"name": name})
            return item["labels"]
        m = re.match(r"/repos/([^/]+/[^/]+)/issues/(\d+)/labels/(.+)$", path)
        if m and method == "DELETE":
            item = self.issues[(m.group(1), int(m.group(2)))]
            name = m.group(3).replace("%20", " ")
            before = len(item["labels"])
            item["labels"] = [l for l in item["labels"] if l["name"] != name]
            if len(item["labels"]) == before:
                raise ErroreGitHub(404, "label not found", path)
            return None
        m = re.match(r"/repos/([^/]+/[^/]+)/issues/(\d+)/comments$", path)
        if m and method == "POST":
            return self.commento_di(m.group(1), int(m.group(2)), body["body"])
        m = re.match(r"/repos/([^/]+/[^/]+)/dispatches$", path)
        if m and method == "POST":
            self.eventi.append((m.group(1), body["event_type"], body["client_payload"]))
            return None
        m = re.match(r"/repos/([^/]+/[^/]+)/commits/([0-9a-f]+)/pulls$", path)
        if m:
            return [i for (r, _), i in self.issues.items()
                    if r == m.group(1) and "head" in i and i["head"]["sha"] == m.group(2)]
        m = re.match(r"/repos/([^/]+/[^/]+)/actions/runs/(\d+)/rerun-failed-jobs$", path)
        if m and method == "POST":
            self.rilanci.append(int(m.group(2)))
            return None
        raise AssertionError(f"chiamata non prevista: {method} {path}")

    def pages(self, path: str):
        self.richieste += 1
        self._rete()
        path = path.split("?")[0] if "/comments" in path or "/check-runs" in path else path
        m = re.match(r"/repos/([^/]+/[^/]+)/issues/(\d+)/comments$", path)
        if m:
            return iter(list(self.comments.get((m.group(1), int(m.group(2))), [])))
        m = re.match(r"/repos/([^/]+/[^/]+)/pulls\?state=closed&base=(\w+)$", path)
        if m:
            return iter([i for (r, _), i in self.issues.items() if r == m.group(1) and "head" in i
                         and i["state"] == "closed" and i["base"]["ref"] == m.group(2)])
        m = re.match(r"/repos/([^/]+/[^/]+)/commits/([0-9a-f]+)/check-runs$", path)
        if m:
            return iter(list(self.checks.get((m.group(1), m.group(2)), [])))
        m = re.match(r"/repos/[^/]+/[^/]+/actions/runs/(\d+)/jobs$", path)
        if m:
            return iter(list(self.jobs[int(m.group(1))]))
        m = re.match(r"/repos/([^/]+/[^/]+)/pulls\?state=(open|closed)(&sort=updated&direction=desc)?$", path)
        if m:
            return iter([i for (r, _), i in self.issues.items() if r == m.group(1) and "head" in i
                         and i["state"] == m.group(2)])
        m = re.match(r"/repos/([^/]+/[^/]+)/issues\?state=open(?:&since=(\S+))?$", path)
        if m:
            return iter([i for (r, _), i in self.issues.items() if r == m.group(1)
                         and i["state"] == "open" and i["updated_at"] >= (m.group(2) or "")])
        raise AssertionError(f"lista non prevista: {path}")

    def commenti(self, repo: str, numero: int) -> list[dict]:
        return list(self.pages(f"/repos/{repo}/issues/{numero}/comments"))

    def commenta(self, repo: str, numero: int, testo: str) -> dict:
        return self.call("POST", f"/repos/{repo}/issues/{numero}/comments", {"body": testo})

    def etichette(self, repo: str, numero: int) -> set:
        return self.etichette_di(repo, numero)

    def aggiungi_etichetta(self, repo: str, numero: int, nome: str) -> None:
        self.call("POST", f"/repos/{repo}/issues/{numero}/labels", {"labels": [nome]})

    def togli_etichetta(self, repo: str, numero: int, nome: str) -> None:
        try:
            self.call("DELETE", f"/repos/{repo}/issues/{numero}/labels/{nome}")
        except ErroreGitHub as exc:
            if exc.status != 404:
                raise

    def manda_evento(self, repo: str, tipo: str, dati: dict) -> None:
        self.call("POST", f"/repos/{repo}/dispatches", {"event_type": tipo, "client_payload": dati})
