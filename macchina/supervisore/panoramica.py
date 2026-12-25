"""The state of every chain at a glance, read from GitHub (P1).

Used by the health check and by the issue «Stato della macchina». Only open
issues with an `agente:` label, updated in the last days, are read; the open
pull requests are read once per repository.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
from typing import Optional

from . import catena as catena_mod, protocollo


@dataclasses.dataclass
class Voce:
    repo: str
    issue: int
    titolo: str
    etichette: set  # issue and pull request together
    catena: catena_mod.Catena
    ultimo: Optional[protocollo.Marcatore]
    minuti: Optional[int]  # since the last transition of the machine

    @property
    def ref(self) -> str:
        return f"{self.repo.split('/')[1]}#{self.issue}"

    @property
    def pr(self) -> Optional[int]:
        return self.catena.numero_pr


def tempo_del_marcatore(ch: catena_mod.Catena, marker: protocollo.Marcatore) -> Optional[str]:
    text = marker.testo()
    for c in reversed(ch.commenti_issue + ch.commenti_pr):
        if text in (c.get("body") or ""):
            return c.get("created_at")
    return None


def minuti_da(iso: Optional[str], ora: dt.datetime) -> Optional[int]:
    if not iso:
        return None
    t = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return int((ora - t).total_seconds() // 60)


def leggi(amb, giorni: int = 7) -> list[Voce]:
    ora = amb.ora()
    since = (ora - dt.timedelta(days=giorni)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out: list[Voce] = []
    for repo in amb.cfg["repository"]:
        aperte = list(amb.gh.pages(f"/repos/{repo}/pulls?state=open"))
        for item in amb.gh.pages(f"/repos/{repo}/issues?state=open&since={since}"):
            if "pull_request" in item:
                continue
            labels = {l["name"] for l in item["labels"]}
            if not any(l.startswith("agente:") for l in labels):
                continue
            ch = catena_mod.leggi(amb.gh, repo, item["number"], amb.autore, aperte=aperte, unite=True)
            last = ch.ultimo()
            when = tempo_del_marcatore(ch, last) if last else None
            out.append(Voce(repo, item["number"], item.get("title", ""), labels | ch.etichette_pr,
                            ch, last, minuti_da(when, ora)))
    return out
