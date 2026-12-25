"""A CI run finished: hand over, fix, re-run or analyse (tecnigrafo#1174, 4.7).

Called by the private workflow on a repository_dispatch "ci-finita" sent by
the public ci-finita.yml, and by lavoro.py right after a push (the CI may
already be over). The event:

    {"repo": "owner/name", "sha": "…", "pr": 34 | null, "evento": "pull_request",
     "run_id": 123, "conclusione": "failure", "annotazioni": ["…"]}

The event is only a wake-up call: the green criterion is computed here, from
GitHub, with verde.valuta.
"""

from __future__ import annotations

import contextlib
import re

from . import catena as catena_mod, guasti, verde
from .github import ErroreGitHub
from .lavoro import Ambiente, evento, scrivi

RILANCIO = re.compile(r"<!-- macchina: rilancio-ci sha=([0-9a-f]{7,40}) -->")


def _pr_del_commit(amb: Ambiente, repo: str, sha: str) -> list[int]:
    try:
        prs = amb.gh.call("GET", f"/repos/{repo}/commits/{sha}/pulls")
    except ErroreGitHub:
        return []
    return [p["number"] for p in prs if p.get("state") == "open"]


def gestisci(amb: Ambiente, ev: dict, bloccato: bool = False) -> list[str]:
    repo, sha = ev["repo"], ev["sha"]
    rcfg = amb.repo_cfg(repo)
    prs = [ev["pr"]] if ev.get("pr") else _pr_del_commit(amb, repo, sha)
    out = []
    for number in prs:
        pr = amb.gh.call("GET", f"/repos/{repo}/pulls/{number}")
        issues = catena_mod.issue_della_pr(pr)
        if bloccato:
            # Called at the end of a job: the lock is the one of its chain only.
            issues = [n for n in issues if n == ev["issue"]]
        if not issues or pr["head"]["sha"] != sha:
            out.append(f"#{number}: commit non più in testa o PR senza issue, ignorato")
            continue
        for issue in issues:
            lock = contextlib.nullcontext(True) if bloccato else amb.stato.blocco(f"catena-{repo}-{issue}")
            with lock:
                out.append(_una(amb, repo, issue, number, sha, rcfg, ev))
    return out


def _una(amb: Ambiente, repo: str, issue: int, number: int, sha: str, rcfg: dict, ev: dict) -> str:
    ch = catena_mod.leggi(amb.gh, repo, issue, amb.autore, number)
    waiting = None
    for m in reversed(ch.marcatori):
        if m.stato == "attesa-ci" and m.sha == sha:
            waiting = m
            break
    if waiting is None or ch.ultimo(waiting.id) != waiting:
        return f"#{number}: nessun lavoro in attesa della CI di {sha[:7]}"
    if ch.marcatori[-1] is not waiting:
        # A run died after sending the next job and before closing the wait
        # (G3, F2), and that job has already started: close the wait only.
        # Counting the rounds again would send a second review.
        scrivi(amb, number, repo, waiting.con(stato="concluso"),
               f"CI di {sha[:7]}: il lavoro successivo era già partito", [], waiting)
        return f"#{number}: lavoro successivo già partito"

    runs = list(amb.gh.pages(f"/repos/{repo}/commits/{sha}/check-runs"))
    res = verde.valuta(sha, runs, rcfg["controlli_attesi"], ev.get("annotazioni") or [],
                       rcfg.get("controlli_ignorati") or [])
    if res.stato in ("in-corso", "mancante"):
        return f"#{number}: CI {res.stato} ({', '.join(res.mancanti) or 'in corso'})"

    giri = ch.giri_fatti()
    if (res.stato == "verde" and not ch.correzione
            and ch.etichette & set(rcfg.get("senza_revisione") or [])):
        # The owner reviews these, not the other agent (in Tecnigrafo the
        # references: docs/agenti/catena.md, "Fine del lavoro"). A correction
        # of the specs is always reviewed.
        if ch.in_decisione() or "ferma" in ch.etichette | ch.etichette_pr:
            return f"#{number}: verde, ma la catena aspetta il responsabile"
        amb.gh.aggiungi_etichetta(repo, number, "pronta")
        guasti.punto("prima-transizione")
        scrivi(amb, number, repo, waiting.con(stato="concluso"),
               f"CI verde su {sha[:7]}: `pronta`, senza revisione di un agente", [], waiting)
        amb.notifica("PR pronta", f"{repo}#{number} (issue #{issue})")
        return f"#{number}: verde, pronta senza revisione"
    if res.stato == "verde":
        nxt_giro = giri + 1
        amb.manda(evento(repo, issue, number, "revisione", nxt_giro, ch.revisore, sha,
                         f"CI verde su {sha[:7]}"))
        guasti.punto("prima-transizione")
        scrivi(amb, number, repo, waiting.con(stato="concluso"),
               f"CI verde su {sha[:7]}: revisione giro {nxt_giro} a {ch.revisore}", [], waiting)
        return f"#{number}: verde, revisione {nxt_giro}"

    # Red.
    already = any(sha in RILANCIO.findall(c.get("body") or "") for c in ch.commenti_pr)
    if res.infrastruttura and not already and res.run_ids:
        for run_id in res.run_ids:
            try:
                amb.gh.call("POST", f"/repos/{repo}/actions/runs/{run_id}/rerun-failed-jobs")
            except ErroreGitHub as exc:
                return f"#{number}: rilancio non riuscito ({exc})"
        amb.gh.commenta(repo, number,
                        f"**Macchina**: CI rossa per un guasto d'infrastruttura su {sha[:7]} "
                        f"({', '.join(res.rossi)}): un rilancio dei soli job falliti, l'unico per "
                        f"questo commit.\n\n<!-- macchina: rilancio-ci sha={sha} -->")
        return f"#{number}: rilancio d'infrastruttura"

    fixes = {m.giro for m in ch.marcatori if m.ruolo == "correzioni-ci"}
    massimo = int(amb.cfg["limiti"]["correzioni_ci_massime"])
    motivo = f"controlli rossi: {', '.join(res.rossi)}"
    if len(fixes) < massimo:
        k = len(fixes) + 1
        amb.manda(evento(repo, issue, number, "correzioni-ci", k, ch.esecutore, sha, motivo))
        guasti.punto("prima-transizione")
        scrivi(amb, number, repo, waiting.con(stato="concluso"),
               f"CI rossa su {sha[:7]}: correzione {k} di {massimo} a {ch.esecutore}", [motivo], waiting)
        return f"#{number}: rossa, correzione {k}"
    if any(m.ruolo == "analisi" for m in ch.marcatori):
        from .lavoro import _ferma
        _ferma(amb, ch, waiting.id, waiting.ruolo, waiting.giro, waiting.agente, waiting.tentativo,
               sha, waiting, "CI ancora rossa dopo correzioni e analisi", [motivo])
        return f"#{number}: fermo"
    amb.manda(evento(repo, issue, number, "analisi", giri, ch.revisore, sha, motivo))
    guasti.punto("prima-transizione")
    scrivi(amb, number, repo, waiting.con(stato="concluso"),
           f"CI rossa dopo {massimo} correzioni: analisi a {ch.revisore}", [motivo], waiting)
    return f"#{number}: analisi"
