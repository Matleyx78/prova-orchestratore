"""Read the state of one chain from GitHub (P1: GitHub is the truth)."""

from __future__ import annotations

import dataclasses
import itertools
import re
from typing import Optional

from . import protocollo
from .github import GitHub

CLOSES = re.compile(r"(?:closes|fixes|resolves)\s+#(\d+)", re.IGNORECASE)
# A line of its own (Tecnigrafo, scripts/catena.py): the same words inside a
# sentence are a quotation.
AVVIA = re.compile(r"^[ \t]*(?:[-*][ \t]+)?Avvia dopo il merge:[ \t]*#(\d+)[ \t\r]*$",
                   re.IGNORECASE | re.MULTILINE)
# Closed pull requests looked at, latest first, to find where a job ended.
CHIUSE_RECENTI = 100
# The states of a job that is not over.
APERTI = ("in-coda", "avviato", "attesa-ci")
GIRO = re.compile(r"Giro di revisione:\s*(\d+)")
REVIEW = re.compile(r"^\s*\**\s*Revisione di (Claude|Codex)", re.IGNORECASE | re.MULTILINE)
ANALYSIS = re.compile(r"^\s*\**\s*Analisi di (Claude|Codex)", re.IGNORECASE | re.MULTILINE)
TRIAGE = re.compile(r"^\s*\**\s*Smistamento di (Claude|Codex)", re.IGNORECASE | re.MULTILINE)
# "Caso diretto: …" in an analysis: cause and correction are in the files of
# the package and there is only one way (Tecnigrafo, docs/agenti/catena.md).
DIRETTO = re.compile(r"^[ \t]*(?:[-*][ \t]+)?\**(?:Perché è un )?caso diretto\**[ \t]*:(?![ \t*]*no\b)",
                     re.IGNORECASE | re.MULTILINE)
# A finding starts its line with its class (AGENTS.md), after an optional
# heading, list marker or bold: "[bloccante] x", "- **[bloccante]** x",
# "1. [facoltativa] x". A class named inside a sentence ("nessuna
# [bloccante]") is not a finding.
CLASS = re.compile(r"^[ \t]*(?:#{1,6}[ \t]+)?(?:(?:[-*+]|\d+[.)])[ \t]+)?(?:\*\*|__)?"
                   r"\[(bloccante|decisione|facoltativa)\]", re.IGNORECASE | re.MULTILINE)


def altro(agente: str) -> str:
    return "codex" if agente == "claude" else "claude"


@dataclasses.dataclass
class Catena:
    repo: str
    issue: int
    etichette: set
    esecutore: Optional[str]
    pr: Optional[dict]
    commenti_issue: list
    commenti_pr: list
    marcatori: list  # protocollo.Marcatore, issue and PR together, oldest first
    testo: str = ""  # description of the issue

    @property
    def revisore(self) -> Optional[str]:
        return altro(self.esecutore) if self.esecutore else None

    @property
    def numero_pr(self) -> Optional[int]:
        return self.pr["number"] if self.pr else None

    @property
    def etichette_pr(self) -> set:
        return {l["name"] for l in (self.pr or {}).get("labels", [])}

    @property
    def correzione(self) -> bool:
        """The pull request corrects a spec and closes no issue."""
        return bool(self.pr) and not CLOSES.search(self.pr.get("body") or "")

    def giri_fatti(self) -> int:
        """Review rounds already written in the pull request."""
        return sum(1 for c in self.commenti_pr if GIRO.search(c.get("body") or "")
                   and REVIEW.search(c.get("body") or ""))

    def revisione(self, agente: str, giro: int, dopo: str = "") -> Optional[dict]:
        """The review comment of ``agente`` for round ``giro``, written after ``dopo``."""
        for c in reversed(self.commenti_pr):
            body = c.get("body") or ""
            m_rev, m_giro = REVIEW.search(body), GIRO.search(body)
            if (m_rev and m_giro and m_rev.group(1).lower() == agente
                    and int(m_giro.group(1)) == giro and c.get("created_at", "") >= dopo):
                return c
        return None

    def avvii(self, id: str) -> list[str]:
        """When the runs of a job started, from their transition comments."""
        return [c["created_at"] for c in self.commenti_issue + self.commenti_pr
                if f"<!-- catena {protocollo.VERSIONE}: id={id} " in (c.get("body") or "")
                and "stato=avviato" in c["body"]]

    def analisi(self, agente: str, dopo: str = "") -> Optional[dict]:
        for c in reversed(self.commenti_pr):
            m = ANALYSIS.search(c.get("body") or "")
            if m and m.group(1).lower() == agente and c.get("created_at", "") >= dopo:
                return c
        return None

    def smistamento(self, agente: str, autore: str, dopo: str = "") -> Optional[dict]:
        """The triage report of ``agente``, in the pull request or in the issue."""
        for c in self._recenti():
            m = TRIAGE.search(c.get("body") or "")
            if (m and m.group(1).lower() == agente and c.get("created_at", "") >= dopo
                    and (c.get("user") or {}).get("login") == autore):
                return c
        return None

    def arresto(self, autore: str, dopo: str = "") -> Optional[dict]:
        """The comment where the executor stopped on at least one [decisione]."""
        for c in self._recenti():
            body = c.get("body") or ""
            if ((c.get("user") or {}).get("login") == autore and c.get("created_at", "") >= dopo
                    and not protocollo.leggi(body) and not TRIAGE.search(body) and not REVIEW.search(body)
                    and conta_classi(body)["decisione"]):
                return c
        return None

    def _recenti(self) -> list:
        return sorted(self.commenti_issue + self.commenti_pr,
                      key=lambda c: (c.get("created_at", ""), c.get("id", 0)), reverse=True)

    def in_decisione(self) -> bool:
        return "decisione" in self.etichette or "decisione" in self.etichette_pr

    def ultimo(self, id: Optional[str] = None) -> Optional[protocollo.Marcatore]:
        return protocollo.ultimo(self.marcatori, id)


def conta_classi(testo: str) -> dict:
    counts = {"bloccante": 0, "decisione": 0, "facoltativa": 0}
    for m in CLASS.finditer(testo or ""):
        counts[m.group(1).lower()] += 1
    return counts


def corregge(pr: dict, issue: int) -> bool:
    """The pull request closes no issue and starts ``issue`` after the merge: a
    correction of the specs written by an agent that stopped on a gap
    (Tecnigrafo, docs/agenti/catena.md, "Ripresa dopo una decisione")."""
    body = pr.get("body") or ""
    return not CLOSES.search(body) and str(issue) in AVVIA.findall(body)


def _catene(commenti: list, autore: str) -> set:
    return {m.catena for m in protocollo.dai_commenti(commenti, autore)}


def correzione_aperta(gh: GitHub, repo: str, issue: int, autore: str, dal: str = "",
                      aperte: Optional[list] = None) -> Optional[dict]:
    """The newest open correction written by the chain of ``issue``.

    A correction may name several issues, but it belongs to the chain that
    wrote it: the one with a marker in its comments or, before the first
    marker, the one whose job was running when it was opened (``dal``). The
    others only start after the merge.
    """
    prs = aperte if aperte is not None else gh.pages(f"/repos/{repo}/pulls?state=open")
    for pr in sorted((p for p in prs if corregge(p, issue)), key=lambda p: -p["number"]):
        chains = _catene(gh.commenti(repo, pr["number"]), autore)
        if f"{repo}#{issue}" in chains or (not chains and dal and pr.get("created_at", "") >= dal):
            return pr
    return None


def _commenti_delle_unite(gh: GitHub, repo: str, issue: int, autore: str, chiudono: bool = False) -> list:
    """The comments of the closed corrections written by the chain and, with
    ``chiudono``, of its closed pull requests that close the issue: an issue
    open again after them was reopened, or they were not merged."""
    path = f"/repos/{repo}/pulls?state=closed&sort=updated&direction=desc"
    out = []
    for pr in itertools.islice(gh.pages(path), CHIUSE_RECENTI):
        if corregge(pr, issue) or (chiudono and str(issue) in CLOSES.findall(pr.get("body") or "")):
            comments = gh.commenti(repo, pr["number"])
            if f"{repo}#{issue}" in _catene(comments, autore):
                out += comments
    return out


def smistamenti_fatti(gh: GitHub, ch: "Catena", autore: str) -> set:
    """The kinds of triage the chain already had, "arresto" and "revisione",
    also in the corrections it wrote and already merged."""
    markers = ch.marcatori + [
        m for m in protocollo.dai_commenti(_commenti_delle_unite(gh, ch.repo, ch.issue, autore), autore)
        if m.catena == f"{ch.repo}#{ch.issue}"]
    return {"revisione" if m.giro else "arresto" for m in markers if m.ruolo == "smistamento"}


def pr_della_issue(gh: GitHub, repo: str, issue: int, autore: str,
                   aperte: Optional[list] = None) -> Optional[dict]:
    """The open pull request the chain works on: the one that closes the issue
    (the newest if several), or a later correction that the chain wrote."""
    aperte = list(aperte if aperte is not None else gh.pages(f"/repos/{repo}/pulls?state=open"))
    found = None
    for pr in aperte:
        if any(int(n) == issue for n in CLOSES.findall(pr.get("body") or "")):
            if found is None or pr["number"] > found["number"]:
                found = pr
    fix = correzione_aperta(gh, repo, issue, autore, aperte=aperte)
    return fix if fix and (found is None or fix["number"] > found["number"]) else found


def issue_della_pr(pr: dict) -> list[int]:
    """The issues whose chain may work on the pull request: the first it closes
    or, when it closes none, the ones it starts after the merge."""
    body = pr.get("body") or ""
    numbers = CLOSES.findall(body)
    return [int(numbers[0])] if numbers else sorted({int(n) for n in AVVIA.findall(body)})


def leggi(gh: GitHub, repo: str, issue: int, autore: str, pr: Optional[int] = None,
          aperte: Optional[list] = None, unite: bool = False, dati: Optional[dict] = None) -> Catena:
    """``unite``: when the last transition is the start of a job on the issue,
    look for its end also in the pull requests already closed. ``dati``: the
    issue, when the caller has just read it from a list."""
    data = dati or gh.call("GET", f"/repos/{repo}/issues/{issue}")
    labels = {l["name"] for l in data.get("labels", [])}
    agents = [l.split(":", 1)[1] for l in labels if l.startswith("agente:")]
    executor = agents[0] if len(agents) == 1 and agents[0] in ("claude", "codex") else None
    pr_data = gh.call("GET", f"/repos/{repo}/pulls/{pr}") if pr else pr_della_issue(gh, repo, issue, autore, aperte)
    # An issue that never started has no comments: nothing to ask for.
    c_issue = [] if dati and dati.get("comments") == 0 else gh.commenti(repo, issue)
    c_pr = gh.commenti(repo, pr_data["number"]) if pr_data else []
    chain = f"{repo}#{issue}"

    def marcatori(comments: list) -> list:
        ordered = sorted(comments, key=lambda c: (c.get("created_at", ""), c.get("id", 0)))
        return [m for m in protocollo.dai_commenti(ordered, autore) if m.catena == chain]
    markers = marcatori(c_issue + c_pr)
    if (unite and markers and markers[-1].stato == "avviato"
            and markers[-1].ruolo in ("esecuzione", "ripresa")):
        # A job that opened a pull request started here and ended there. Once
        # it is closed, a correction merged or an issue reopened, the job would
        # look never finished (#1225 of Tecnigrafo, 27/12/2026). Nothing goes
        # on in a closed pull request, not even the wait for its CI.
        closed = _commenti_delle_unite(gh, repo, issue, autore, chiudono=True)
        texts = {m.testo() for m in marcatori(closed)}
        markers = [m.con(stato="concluso") if m.testo() in texts and m.stato in APERTI else m
                   for m in marcatori(c_issue + c_pr + closed)]
    # A role swap would be recorded in esecutore= (R5); D11 dropped it, but
    # the field stays the source when present.
    if markers:
        executor = markers[-1].esecutore
    return Catena(repo, issue, labels, executor, pr_data, c_issue, c_pr, markers,
                  data.get("body") or "")
