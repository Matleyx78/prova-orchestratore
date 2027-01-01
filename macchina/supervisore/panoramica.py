"""The state of every chain at a glance, read from GitHub (P1).

Used by the health check and by the issue «Stato della macchina». Only open
issues with an `agente:` label are read, updated in the last days or worked on
by an open pull request updated in the last days: once there is a pull request
the machine and the agents write in it, and the issue stays as it was (the
pilot, 26/12/2026: chains resumed after eight days were not seen). The open
pull requests are read once per repository. An issue comes from that list and is
not read again, and one without comments costs no request: after the opening of
a stage most of them never started (01/01/2027: 81 out of 87, 200 requests for
every event, and the hourly limit of GitHub was over).
"""

from __future__ import annotations

import dataclasses
import datetime as dt
from typing import Optional

from . import catena as catena_mod, protocollo
from .github import ErroreGitHub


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


def _issue_recenti(amb, repo: str, aperte: list, since: str) -> list[dict]:
    """The open issues updated after ``since``, or with an open pull request
    updated after it."""
    items = [i for i in amb.gh.pages(f"/repos/{repo}/issues?state=open&since={since}")
             if "pull_request" not in i]
    seen = {i["number"] for i in items}
    for pr in aperte:
        if pr["updated_at"] < since:
            continue
        for number in catena_mod.issue_della_pr(pr):
            if number in seen:
                continue
            seen.add(number)
            try:
                item = amb.gh.call("GET", f"/repos/{repo}/issues/{number}")
            except ErroreGitHub as exc:
                if exc.status != 404:
                    raise
                continue  # a number that is not an issue, written in a description
            if item["state"] == "open" and "pull_request" not in item:
                items.append(item)
    return items


def leggi(amb, giorni: int = 7) -> list[Voce]:
    ora = amb.ora()
    since = (ora - dt.timedelta(days=giorni)).strftime("%Y-%m-%dT%H:%M:%SZ")
    out: list[Voce] = []
    for repo in amb.cfg["repository"]:
        aperte = list(amb.gh.pages(f"/repos/{repo}/pulls?state=open"))
        for item in _issue_recenti(amb, repo, aperte, since):
            labels = {l["name"] for l in item["labels"]}
            if not any(l.startswith("agente:") for l in labels):
                continue
            ch = catena_mod.leggi(amb.gh, repo, item["number"], amb.autore, aperte=aperte, unite=True,
                                  dati=item)
            last = ch.ultimo()
            when = tempo_del_marcatore(ch, last) if last else None
            out.append(Voce(repo, item["number"], item.get("title", ""), labels | ch.etichette_pr,
                            ch, last, minuti_da(when, ora)))
    return out
