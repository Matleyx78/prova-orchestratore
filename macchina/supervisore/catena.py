"""Read the state of one chain from GitHub (P1: GitHub is the truth)."""

from __future__ import annotations

import dataclasses
import re
from typing import Optional

from . import protocollo
from .github import GitHub

CLOSES = re.compile(r"(?:closes|fixes|resolves)\s+#(\d+)", re.IGNORECASE)
GIRO = re.compile(r"Giro di revisione:\s*(\d+)")
REVIEW = re.compile(r"^\s*\**\s*Revisione di (Claude|Codex)", re.IGNORECASE | re.MULTILINE)
ANALYSIS = re.compile(r"^\s*\**\s*Analisi di (Claude|Codex)", re.IGNORECASE | re.MULTILINE)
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

    def analisi(self, agente: str, dopo: str = "") -> Optional[dict]:
        for c in reversed(self.commenti_pr):
            m = ANALYSIS.search(c.get("body") or "")
            if m and m.group(1).lower() == agente and c.get("created_at", "") >= dopo:
                return c
        return None

    def in_decisione(self) -> bool:
        return "decisione" in self.etichette or "decisione" in self.etichette_pr

    def ultimo(self, id: Optional[str] = None) -> Optional[protocollo.Marcatore]:
        return protocollo.ultimo(self.marcatori, id)


def conta_classi(testo: str) -> dict:
    counts = {"bloccante": 0, "decisione": 0, "facoltativa": 0}
    for m in CLASS.finditer(testo or ""):
        counts[m.group(1).lower()] += 1
    return counts


def pr_della_issue(gh: GitHub, repo: str, issue: int, aperte: Optional[list] = None) -> Optional[dict]:
    """The open pull request that closes the issue (the newest if several)."""
    found = None
    for pr in (aperte if aperte is not None else gh.pages(f"/repos/{repo}/pulls?state=open")):
        if any(int(n) == issue for n in CLOSES.findall(pr.get("body") or "")):
            if found is None or pr["number"] > found["number"]:
                found = pr
    return found


def issue_della_pr(pr: dict) -> Optional[int]:
    numbers = CLOSES.findall(pr.get("body") or "")
    return int(numbers[0]) if numbers else None


def leggi(gh: GitHub, repo: str, issue: int, autore: str, pr: Optional[int] = None,
          aperte: Optional[list] = None) -> Catena:
    data = gh.call("GET", f"/repos/{repo}/issues/{issue}")
    labels = {l["name"] for l in data.get("labels", [])}
    agents = [l.split(":", 1)[1] for l in labels if l.startswith("agente:")]
    executor = agents[0] if len(agents) == 1 and agents[0] in ("claude", "codex") else None
    pr_data = gh.call("GET", f"/repos/{repo}/pulls/{pr}") if pr else pr_della_issue(gh, repo, issue, aperte)
    c_issue = gh.commenti(repo, issue)
    c_pr = gh.commenti(repo, pr_data["number"]) if pr_data else []
    markers = protocollo.dai_commenti(
        sorted(c_issue + c_pr, key=lambda c: (c.get("created_at", ""), c.get("id", 0))), autore)
    chain = f"{repo}#{issue}"
    markers = [m for m in markers if m.catena == chain]
    # A role swap would be recorded in esecutore= (R5); D11 dropped it, but
    # the field stays the source when present.
    if markers:
        executor = markers[-1].esecutore
    return Catena(repo, issue, labels, executor, pr_data, c_issue, c_pr, markers,
                  data.get("body") or "")
