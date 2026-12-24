"""Guard on the submodule pointer (tecnigrafo#1174, G19).

An issue may depend on a package of the repository mounted as a submodule
("**Dipende da:** owner/solid-space#N"). Its work can start only when that
package is merged and the issue names the commit to point the submodule to, in
the line "**Sottomodulo di solid-space:** <commit>". Only dipendenze.py of the
repository writes that line; scripts/avvia.sh applies the same rule before
sending a job. This guard catches the jobs that do not come from avvia.sh.

The rule, as in avvia.sh:

    dependency open                          wait
    closed by a merged pull request, no line wait
    closed by a merged pull request, line    start
    closed without a pull request            start (no commit to point to)

It looks only at the dependencies on the submodule repository, named in
macchina.toml ([repository."…".sottomodulo]); without that entry it is off.
"""

from __future__ import annotations

import re
from typing import Optional

from .github import ErroreGitHub, GitHub

DIPENDE = re.compile(r"^\*\*Dipende da:\*\*[^\r\n]*", re.MULTILINE)
RIFERIMENTO = re.compile(r"(?:\b([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+))?#(\d+)\b")
CHIUDE = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\b:?\s+#(\d+)\b", re.IGNORECASE)


def dipendenze(testo: str, casa: str) -> list[tuple[str, int]]:
    """The issues of the "Dipende da" line; text in brackets is a note."""
    line = DIPENDE.search(testo or "")
    out: list[tuple[str, int]] = []
    if line:
        for repo, number in RIFERIMENTO.findall(re.sub(r"\([^)]*\)", "", line.group(0))):
            if (repo or casa, int(number)) not in out:
                out.append((repo or casa, int(number)))
    return out


def ha_riga(testo: str, riga: str) -> bool:
    return re.search(rf"^\*\*{re.escape(riga)}:\*\*[ \t]*[0-9a-f]{{7,40}}\b", testo or "",
                     re.MULTILINE) is not None


def _merge_che_chiude(gh: GitHub, repo: str, issue: int, ramo: str) -> Optional[dict]:
    """A pull request merged into the main branch of ``repo`` that closes ``issue``."""
    seen = set()
    for event in gh.pages(f"/repos/{repo}/issues/{issue}/timeline"):
        src = (event.get("source") or {}).get("issue") or {}
        number = src.get("number")
        where = (src.get("repository") or {}).get("full_name") or repo
        if (event.get("event") != "cross-referenced" or number in seen
                or where.lower() != repo.lower()
                or not (src.get("pull_request") or {}).get("merged_at")):
            continue
        seen.add(number)
        pull = gh.call("GET", f"/repos/{repo}/pulls/{number}")
        if (pull.get("merged_at") and pull["base"]["ref"] == ramo
                and issue in {int(n) for n in CHIUDE.findall(pull.get("body") or "")}):
            return pull
    return None


def attese(gh: GitHub, rcfg: dict, casa: str, testo: str) -> list[str]:
    """Why the work on an issue with this text cannot start yet; empty if it can.

    A read that fails is a reason to wait, not an error: the job stays in the
    queue and «Salute» tries again, instead of being lost with the event.
    """
    sub = rcfg.get("sottomodulo") or {}
    repo = sub.get("repository")
    if not repo:
        return []
    riga = sub["riga"]
    out = []
    for where, number in dipendenze(testo, casa):
        if where.lower() != repo.lower():
            continue
        try:
            if gh.call("GET", f"/repos/{repo}/issues/{number}")["state"] != "closed":
                out.append(f"{repo}#{number} è ancora aperta")
            elif not ha_riga(testo, riga):
                pull = _merge_che_chiude(gh, repo, number, sub.get("ramo_principale", "main"))
                if pull:
                    out.append(f"{repo}#{number} è chiusa dalla pull request {repo}#{pull['number']}, "
                               f"ma nella issue manca la riga «{riga}»")
        except ErroreGitHub as exc:
            out.append(f"{repo}#{number} non si legge (GitHub {exc.status})")
        except OSError:  # URLError, timeouts, connection reset
            out.append(f"{repo}#{number} non si legge (GitHub non risponde)")
    return out
