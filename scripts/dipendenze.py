#!/usr/bin/env python3
"""Dependencies of the issues on the second test repository (tecnigrafo#1174, G19).

Reduced version of scripts/dipendenze.py, sottomodulo.py and liberati.py of
Tecnigrafo. An issue names what it waits for in the line

    **Dipende da:** owner/repo#N, #M

and, after a package of the repository of the submodule, the commit to point
third_party/solid-space to, in the line

    **Sottomodulo di solid-space:** <commit> (chiude … con la pull request …)

Usage:
    dipendenze.py --pronta <issue>              may the work on the issue start?
    dipendenze.py --sottomodulo [--applica]     write the missing lines
    dipendenze.py --controlla-puntatore <commit> --pr <pr>
    dipendenze.py --liberate                    free issues not started yet

--pronta: an issue waits while a dependency is open, or while one of the
submodule repository was closed by a merged pull request and the line is
missing. A dependency closed without a merge (a request, a decision) moves no
submodule: nothing to wait for.
--sottomodulo only adds a missing line; it never changes one.

Exit status: 0 yes / right / done, 1 no / wrong / something to check by hand,
2 a read or a write failed. Environment: GH_TOKEN, GITHUB_REPOSITORY,
SS_REPO (repository of the submodule).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"
HOME = "Matleyx78/prova-orchestratore"
SS_REPO = "Matleyx78/solid-space-prova"
MAIN = "main"
LINE = "**Sottomodulo di solid-space:**"
LINE_RE = re.compile(r"^\*\*Sottomodulo di solid-space:\*\*[ \t]*([0-9a-f]{7,40})\b", re.M)
DEPS_RE = re.compile(r"^\*\*Dipende da:\*\*[^\r\n]*", re.M)
REF_RE = re.compile(r"(?:\b([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+))?#(\d+)\b")
CLOSES = r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\b:?\s+"
STOPPED = {"AA-Presa in carico", "decisione", "ferma", "avvia-da-chat"}
STARTED_RE = re.compile(r"<!-- catena v1:|^\s*@(?:claude|codex)\b|Presa in carico", re.M | re.I)


class Failure(Exception):
    """A read or a write failed: exit status 2."""


class GitHub:
    """The calls to GitHub; the tests replace it."""

    def __init__(self, token: str):
        self.token = token

    def call(self, method: str, path: str, body: dict | None = None):
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(f"{API}/{path}", method=method, headers=headers,
                                     data=json.dumps(body).encode() if body is not None else None)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            raise Failure(f"{method} {path}: HTTP {exc.code}") from exc
        except (OSError, ValueError) as exc:
            raise Failure(f"{method} {path}: {exc}") from exc

    def pages(self, path: str) -> list:
        out: list = []
        sep = "&" if "?" in path else "?"
        page = 1
        while True:
            batch = self.call("GET", f"{path}{sep}per_page=100&page={page}") or []
            out += batch
            if len(batch) < 100:
                return out
            page += 1


def refs(body: str, home: str) -> list[tuple[str, int]]:
    """The issues of the "Dipende da" line; text in brackets is a note."""
    line = DEPS_RE.search(body or "")
    out: list[tuple[str, int]] = []
    if line:
        for repo, number in REF_RE.findall(re.sub(r"\([^)]*\)", "", line.group(0))):
            ref = (repo or home, int(number))
            if ref not in out:
                out.append(ref)
    return out


def same(a: str, b: str) -> bool:
    return a.lower() == b.lower()


def closed_numbers(text: str) -> list[int]:
    """The issues of the same repository that a pull request text closes."""
    return [int(n) for n in re.findall(rf"{CLOSES}#(\d+)\b", text or "", re.I)]


def closing(gh: GitHub, repo: str, issue: int) -> dict | None:
    """The latest pull request merged into main of `repo` that closes `issue`.
    The timeline lists the pull requests that mention the issue."""
    found = []
    seen = set()
    for event in gh.pages(f"repos/{repo}/issues/{issue}/timeline"):
        src = (event.get("source") or {}).get("issue") or {}
        number = src.get("number")
        where = (src.get("repository") or {}).get("full_name") or repo
        if (event.get("event") != "cross-referenced" or number in seen or not same(where, repo)
                or not (src.get("pull_request") or {}).get("merged_at")):
            continue
        seen.add(number)
        pull = gh.call("GET", f"repos/{repo}/pulls/{number}")
        if (issue in closed_numbers(pull.get("body")) and pull.get("merged_at")
                and pull.get("merge_commit_sha") and pull["base"]["ref"] == MAIN):
            found.append(pull)
    return max(found, key=lambda p: (p["merged_at"], p["number"])) if found else None


def waits(gh: GitHub, home: str, ss_repo: str, body: str) -> list[str]:
    """Why the work on an issue with this text cannot start yet; empty if it can."""
    out = []
    for repo, number in refs(body, home):
        name = f"#{number}" if same(repo, home) else f"{repo}#{number}"
        if gh.call("GET", f"repos/{repo}/issues/{number}")["state"] != "closed":
            out.append(f"{name} è ancora aperta")
        elif same(repo, ss_repo) and not LINE_RE.search(body):
            pull = closing(gh, repo, number)
            if pull:
                out.append(f"{name} è chiusa da {pull['merge_commit_sha'][:7]}, ma manca la riga "
                           "«Sottomodulo di solid-space»")
    return out


def open_issues(gh: GitHub, home: str) -> tuple[list[dict], list[dict]]:
    """Open issues with a "Dipende da" line, and open pull requests."""
    items = gh.pages(f"repos/{home}/issues?state=open")
    return ([i for i in items if "pull_request" not in i and refs(i.get("body"), home)],
            [i for i in items if "pull_request" in i])


def write_lines(gh: GitHub, home: str, ss_repo: str, apply: bool) -> int:
    status = 0
    for item in open_issues(gh, home)[0]:
        number, body = item["number"], item["body"]
        deps = [n for repo, n in refs(body, home) if same(repo, ss_repo)]
        if not deps or LINE_RE.search(body):
            continue
        if any(gh.call("GET", f"repos/{ss_repo}/issues/{n}")["state"] != "closed" for n in deps):
            print(f"#{number}: a dependency is still open")
            continue
        pulls = {n: closing(gh, ss_repo, n) for n in deps}
        if not any(pulls.values()):
            print(f"#{number}: no merge closes its dependencies, no commit to point to")
            continue
        n, best = max(((n, p) for n, p in pulls.items() if p), key=lambda x: (x[1]["merged_at"], x[1]["number"]))
        line = (f"{LINE} {best['merge_commit_sha']} (chiude {ss_repo}#{n} con la pull request "
                f"{ss_repo}#{best['number']})")
        print(f"#{number}: {line}")
        if not apply:
            continue
        # Someone may have edited the issue since the first read.
        if (gh.call("GET", f"repos/{home}/issues/{number}").get("body") or "") != body:
            print(f"#{number}: text changed meanwhile, left to the next run")
            status = 1
            continue
        end = DEPS_RE.search(body).end()
        gh.call("PATCH", f"repos/{home}/issues/{number}", {"body": f"{body[:end]}\n{line}{body[end:]}"})
    return status


def check_pointer(gh: GitHub, home: str, ss_repo: str, commit: str, pr: int) -> list[str]:
    """What is wrong in moving the submodule to `commit` in the pull request."""

    def compare(base: str, head: str) -> str:
        try:
            return gh.call("GET", f"repos/{ss_repo}/compare/{base}...{head}")["status"]
        except Failure:
            return "unknown commit"

    errors = []
    status = compare(commit, MAIN)
    if status not in ("identical", "ahead"):
        errors.append(f"{commit} is not a commit of {MAIN} of {ss_repo} ({status})")
    for number in closed_numbers(gh.call("GET", f"repos/{home}/pulls/{pr}").get("body")):
        line = LINE_RE.search(gh.call("GET", f"repos/{home}/issues/{number}").get("body") or "")
        if not line:
            errors.append(f"#{number} has no line \"{LINE} <commit>\"")
            continue
        status = compare(line.group(1), commit)
        if status not in ("identical", "ahead"):
            errors.append(f"{commit} does not contain {line.group(1)}, the commit that #{number} names ({status})")
    return errors


def free(gh: GitHub, home: str, ss_repo: str) -> list[int]:
    """Open issues with dependencies, all satisfied, that nobody has started.
    Issues without a "Dipende da" line are started by hand, never here."""
    issues, pulls = open_issues(gh, home)
    named = {n for p in pulls for n in closed_numbers(p.get("body"))}
    owner = home.split("/")[0]
    out = []
    for item in issues:
        labels = {l["name"] for l in item["labels"]}
        if (item["number"] in named or labels & STOPPED
                or not any(l.startswith("agente:") for l in labels)):
            continue
        if any(same(c["user"]["login"], owner) and STARTED_RE.search(c.get("body") or "")
               for c in gh.pages(f"repos/{home}/issues/{item['number']}/comments")):
            continue
        if not waits(gh, home, ss_repo, item["body"]):
            out.append(item["number"])
    return sorted(out)


def main(argv: list[str] | None = None, gh: GitHub | None = None) -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--pronta", type=int, metavar="ISSUE")
    mode.add_argument("--sottomodulo", action="store_true")
    mode.add_argument("--controlla-puntatore", metavar="COMMIT")
    mode.add_argument("--liberate", action="store_true")
    parser.add_argument("--applica", action="store_true")
    parser.add_argument("--pr", type=int)
    args = parser.parse_args(argv)
    if args.controlla_puntatore and args.pr is None:
        parser.error("--controlla-puntatore needs --pr")
    home = os.environ.get("GITHUB_REPOSITORY") or HOME
    ss_repo = os.environ.get("SS_REPO") or SS_REPO
    gh = gh or GitHub(os.environ.get("GH_TOKEN", ""))
    try:
        if args.sottomodulo:
            return write_lines(gh, home, ss_repo, args.applica)
        if args.liberate:
            print(*free(gh, home, ss_repo), sep="\n")
            return 0
        if args.pronta is not None:
            problems = waits(gh, home, ss_repo, gh.call("GET", f"repos/{home}/issues/{args.pronta}").get("body") or "")
        else:
            problems = check_pointer(gh, home, ss_repo, args.controlla_puntatore, args.pr)
    except Failure as exc:
        print(exc, file=sys.stderr)
        return 2
    print(*problems, sep="\n")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
