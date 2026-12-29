"""A CI run finished: hand over, fix, re-run or analyse (tecnigrafo#1174, 4.7).

Called by the private workflow on a repository_dispatch "ci-finita" sent by
the public ci-finita.yml, and by lavoro.py right after a push (the CI may
already be over). The event:

    {"repo": "owner/name", "sha": "…", "pr": 34 | null, "evento": "pull_request",
     "run_id": 123, "conclusione": "failure", "annotazioni": ["…"]}

The event is only a wake-up call: the green criterion is computed here, from
GitHub, with verde.valuta.

With ``revisione_subito`` in the entry of the repository the review does not
wait for the CI: when the checks of the commit are still running, the review
is sent at once and the wait of the executor is closed. `pronta` still needs
the green CI: a review without blockers that ends before the CI takes the
wait over (its marker goes to "attesa-ci"), and the CI that finishes then
gives `pronta` or, red, a correction to the executor. A review with blockers
goes to the corrections as always, whatever the CI of that commit says.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import re
from typing import Optional

from . import catena as catena_mod, guasti, testi, verde
from .github import ErroreGitHub
from .lavoro import Ambiente, evento, scrivi

RILANCIO = re.compile(r"<!-- macchina: rilancio-ci sha=([0-9a-f]{7,40}) -->")
# Minutes for the workflow of the repository to run the jobs again.
ATTESA_RILANCIO = 30


def _pr_del_commit(amb: Ambiente, repo: str, sha: str) -> list[int]:
    try:
        prs = amb.gh.call("GET", f"/repos/{repo}/commits/{sha}/pulls")
    except ErroreGitHub:
        return []
    return [p["number"] for p in prs if p.get("state") == "open"]


def _senza_macchina(amb: Ambiente, repo: str, number: int, sha: str, res: verde.Esito,
                    rilanci: int) -> Optional[str]:
    """The outcome when every red job was cancelled before it got a machine of
    GitHub; None when any job really ran.

    The repository runs these jobs again by itself, ``rilanci`` times (in
    Tecnigrafo rilancia.yml): wait for it, then stop for the owner. The wait
    for the CI stays the last transition of the chain, so `/riavvia` looks at
    the CI again, and no agent works on a failure that is not in the code.

    The list of the jobs has the machine of each one. The message («not
    acquired») is in the annotations, that the token of the machine cannot read.
    """
    jobs = [j for run_id in res.run_ids
            for j in amb.gh.pages(f"/repos/{repo}/actions/runs/{run_id}/jobs")]
    red = [j for j in jobs if j["name"] in res.rossi]
    if {j["name"] for j in red} != set(res.rossi):
        return None
    if any(j["status"] != "completed" for j in red):
        # Started again after the checks were read.
        return f"#{number}: CI ripartita"
    if any(j["conclusion"] != "cancelled" or j.get("runner_name") for j in red):
        return None
    tentativo = min(j["run_attempt"] for j in red)
    fine = max(dt.datetime.fromisoformat(j["completed_at"].replace("Z", "+00:00"))
               for j in jobs if j["completed_at"])
    if tentativo <= rilanci and amb.ora() - fine <= dt.timedelta(minutes=ATTESA_RILANCIO):
        return f"#{number}: job senza macchina, aspetto il rilancio del repository (tentativo {tentativo})"
    motivo = f"GitHub non ha trovato una macchina per {', '.join(res.rossi)}"
    amb.gh.commenta(repo, number, testi.commento(f"fermo: {motivo}", [
        f"commit {sha[:7]}, tentativo {tentativo} della CI: non è un errore del codice",
        *(f"https://github.com/{repo}/actions/runs/{i}" for i in res.run_ids),
        "Tocca al responsabile: nella pagina della CI premi «Re-run failed jobs», poi scrivi `/riavvia` "
        "nella issue. La catena riprende da qui quando la CI finisce."], ""))
    amb.gh.aggiungi_etichetta(repo, number, "ferma")
    amb.notifica("Catena ferma", f"{repo}#{number}: {motivo}")
    return f"#{number}: fermo, job senza macchina"


def senza_revisione(ch: catena_mod.Catena, rcfg: dict) -> bool:
    """The owner reviews these, not the other agent (in Tecnigrafo the
    references: docs/agenti/catena.md, "Fine del lavoro"). A correction of the
    specs is always reviewed."""
    return not ch.correzione and bool(ch.etichette & set(rcfg.get("senza_revisione") or []))


def valuta(amb: Ambiente, repo: str, sha: str, rcfg: dict, annotazioni: Optional[list] = None) -> verde.Esito:
    """The green criterion on the checks of a commit, read now."""
    runs = list(amb.gh.pages(f"/repos/{repo}/commits/{sha}/check-runs"))
    return verde.valuta(sha, runs, rcfg["controlli_attesi"], annotazioni or [],
                        rcfg.get("controlli_ignorati") or [])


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
        # A job at work on the chain holds its lock for the whole session, and
        # looks at the CI itself when it ends (lavoro.py). Waiting for it kept
        # a runner busy until the 15 minutes of ci-finita.yml (29/12/2026, a
        # review started before the end of the CI): wait only for a job that
        # is ending, then leave the CI to it.
        attesa = float(amb.cfg["limiti"].get("ci_attesa_blocco_secondi", 60))
        for issue in issues:
            lock = (contextlib.nullcontext(True) if bloccato
                    else amb.stato.blocco_entro(f"catena-{repo}-{issue}", attesa))
            with lock as libero:
                if not libero:
                    out.append(f"#{number}: un lavoro è in corso sulla catena #{issue}, "
                               f"la CI di {sha[:7]} la guarda lui alla fine")
                    continue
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
    if "ferma" in ch.etichette | ch.etichette_pr:
        # The next job would be refused, and the wait closed for nothing.
        return f"#{number}: la catena ha `ferma`, tocca al responsabile"

    res = valuta(amb, repo, sha, rcfg, ev.get("annotazioni"))
    giri = ch.giri_fatti()
    if res.stato in ("in-corso", "mancante"):
        if (rcfg.get("revisione_subito") and waiting.ruolo != "revisione"
                and not senza_revisione(ch, rcfg) and not ch.in_decisione()):
            # The review starts now and looks at the CI when it ends (lavoro.py).
            nxt_giro = giri + 1
            amb.manda(evento(repo, issue, number, "revisione", nxt_giro, ch.revisore, sha,
                             f"CI di {sha[:7]} ancora in corso", anticipata=1))
            guasti.punto("prima-transizione")
            scrivi(amb, number, repo, waiting.con(stato="concluso"),
                   f"CI di {sha[:7]} in corso: revisione giro {nxt_giro} a {ch.revisore} senza aspettarla",
                   ["`pronta` solo con la CI verde: la macchina la guarda alla fine della revisione"],
                   waiting)
            return f"#{number}: CI in corso, revisione {nxt_giro} anticipata"
        return f"#{number}: CI {res.stato} ({', '.join(res.mancanti) or 'in corso'})"

    if res.stato == "verde" and waiting.ruolo == "revisione":
        # A review without blockers that ended before the CI (revisione_subito).
        amb.gh.aggiungi_etichetta(repo, number, "pronta")
        guasti.punto("prima-transizione")
        scrivi(amb, number, repo, waiting.con(stato="concluso"),
               f"CI verde su {sha[:7]}, revisione giro {waiting.giro} senza [bloccante]: `pronta`",
               [], waiting)
        amb.notifica("PR pronta", f"{repo}#{number} (issue #{issue})")
        return f"#{number}: verde, pronta dopo la revisione"
    if res.stato == "verde" and senza_revisione(ch, rcfg):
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
    rilanci = rcfg.get("rilanci_senza_macchina")
    if rilanci is not None and res.infrastruttura and res.run_ids:
        out = _senza_macchina(amb, repo, number, sha, res, int(rilanci))
        if out:
            return out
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
