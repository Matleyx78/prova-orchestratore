"""One job of the chain: reconcile, start the agent, check, hand over.

Called by the private workflow lavoro.yml on a repository_dispatch "lavoro".
The event (client_payload, at most 10 top-level keys) is:

    {"repo": "owner/name", "issue": 12, "pr": 34 | null, "ruolo": "revisione",
     "giro": 1, "agente": "claude", "sha": "…" | null, "motivo": "…",
     "opzioni": {"impegno": "high", "modello": "…", "tentativo": 2, "escalation": 1,
                 "dopo": 56, "anticipata": 1, "prosegue": 1}}

``dopo`` is the pull request whose merge starts the issue ("Avvia dopo il
merge"): a chain already started once starts again, once per merge.
``anticipata`` marks a review sent while the CI of the commit was still
running (``revisione_subito``, ci.py): the message says so to the reviewer.
``prosegue`` counts the times a job that ran out of time went on by itself.

A "smistamento" of round 0 is about a stop of the executor and goes to the
reviewer; from round 1 it is about that review and goes to the executor.

Order of writes, so that a crash anywhere can be repeated without doubles:
the next job is sent first (its id makes it idempotent), the marker last.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import pathlib
import re
import shutil
import sys
import time
import uuid
from typing import Callable, Optional

from . import agenti, catena as catena_mod, configurazione, guasti, protocollo, puntatore, stato as stato_mod, testi
from .github import ErroreGitHub, GitHub, con_ripetizioni

RUOLI_ESECUTORE = {"esecuzione", "correzioni", "correzioni-ci", "ripresa"}
RUOLI_REVISORE = {"revisione", "analisi"}
# Roles that start work on an issue: they wait for the submodule pointer (G19).
RUOLI_CON_PUNTATORE = {"esecuzione", "ripresa"}
RUOLI_SU_PR = {"revisione", "correzioni", "correzioni-ci", "analisi"}


class Rifiuto(Exception):
    """The event is not valid: nothing is written on GitHub."""


@dataclasses.dataclass
class Ambiente:
    gh: GitHub
    cfg: dict
    modelli: configurazione.Modelli
    stato: stato_mod.Stato
    avvia: Callable[..., agenti.Lettura]
    token_agenti: Callable[[str], str]
    notifica: Callable[[str, str], None]
    ora: Callable[[], dt.datetime] = lambda: dt.datetime.now(dt.timezone.utc)
    dormi: Callable[[float], None] = time.sleep
    spazio_libero_gb: Callable[[pathlib.Path], float] = (
        lambda p: shutil.disk_usage(p if p.exists() else pathlib.Path("/")).free / 2**30)
    registri: Optional[pathlib.Path] = None
    # Rewrites the issue «Stato della macchina»; a no-op in tests.
    aggiorna_stato: Callable[[str], None] = lambda origine: None

    @property
    def autore(self) -> str:
        return self.cfg["autore"]

    @property
    def privato(self) -> str:
        return self.cfg["repo_privato"]

    def repo_cfg(self, repo: str) -> dict:
        try:
            return self.cfg["repository"][repo]
        except KeyError:
            raise Rifiuto(f"repository non configurato: {repo}") from None

    def manda(self, evento: dict) -> None:
        self.gh.manda_evento(self.privato, "lavoro", evento)


def evento(repo: str, issue: int, pr: Optional[int], ruolo: str, giro: int, agente: str,
           sha: Optional[str] = None, motivo: str = "", **opzioni) -> dict:
    return {"repo": repo, "issue": issue, "pr": pr, "ruolo": ruolo, "giro": giro,
            "agente": agente, "sha": sha, "motivo": motivo,
            "opzioni": {k: v for k, v in opzioni.items() if v is not None}}


def id_evento(ev: dict) -> str:
    return (ev.get("opzioni") or {}).get("id") or protocollo.id_lavoro(ev["issue"], ev["ruolo"], ev["giro"])


def _valida(ev: dict) -> None:
    for key in ("repo", "issue", "ruolo", "giro", "agente"):
        if key not in ev:
            raise Rifiuto(f"evento senza {key}")
    if ev["ruolo"] not in protocollo.RUOLI:
        raise Rifiuto(f"ruolo sconosciuto: {ev['ruolo']}")
    if ev["agente"] not in protocollo.AGENTI:
        raise Rifiuto(f"agente sconosciuto: {ev['agente']}")
    if not isinstance(ev["issue"], int) or not isinstance(ev["giro"], int):
        raise Rifiuto("issue e giro devono essere numeri")
    if ev["ruolo"] in RUOLI_SU_PR and not ev.get("pr"):
        raise Rifiuto(f"il ruolo {ev['ruolo']} richiede la pull request")
    if ev["ruolo"] == "smistamento" and ev["giro"] and not ev.get("pr"):
        raise Rifiuto("lo smistamento di una revisione richiede la pull request")
    if not isinstance((ev.get("opzioni") or {}).get("dopo") or 0, int):
        raise Rifiuto("dopo deve essere il numero di una pull request")
    if len(ev) > 10:
        raise Rifiuto("client_payload con più di 10 chiavi")


def scrivi(amb: Ambiente, numero: int, repo: str, marcatore: protocollo.Marcatore,
           titolo: str, righe: list[str], prec: Optional[protocollo.Marcatore]) -> bool:
    """Write a transition comment unless it was already written (R1)."""
    if not protocollo.e_nuovo(prec, marcatore):
        return False
    amb.gh.commenta(repo, numero, testi.commento(titolo, righe, marcatore.testo()))
    if guasti.acceso("timeout-dopo-scrittura"):
        raise TimeoutError("timeout simulato dopo una scrittura riuscita")
    return True


def esegui(amb: Ambiente, ev: dict) -> str:
    """Run one job. Returns a short outcome for the log of the workflow."""
    _valida(ev)
    repo, issue, ruolo, giro, agente = ev["repo"], ev["issue"], ev["ruolo"], ev["giro"], ev["agente"]
    rcfg = amb.repo_cfg(repo)
    opz = ev.get("opzioni") or {}
    job_id = id_evento(ev)

    with amb.stato.blocco(f"catena-{repo}-{issue}"):
        ch = catena_mod.leggi(amb.gh, repo, issue, amb.autore, ev.get("pr"), unite=True)
        if opz.get("dopo") and ruolo == "esecuzione" and not opz.get("id") and ch.marcatori:
            # The merge of a correction restarts the package that stopped: its
            # first execution is over, so this one has an id of its own.
            nuovo_id = f"{issue}-esecuzione-dopo-{opz['dopo']}"
            last = ch.marcatori[-1]
            if last.id != nuovo_id and last.stato in ("in-coda", "avviato", "attesa-ci"):
                return f"{nuovo_id}: la catena sta già lavorando ({last.id}, {last.stato})"
            opz = dict({k: v for k, v in opz.items() if k != "dopo"}, id=nuovo_id)
            ev, job_id = dict(ev, opzioni=opz), nuovo_id
        prec = ch.ultimo(job_id)
        tentativo = int(opz.get("tentativo") or 1)

        # Reconciliation: repeated events and crashed runs (R1, R8). A restart
        # asked by the owner (opzioni.riavvio, from avvia.sh or passa.sh) always
        # gets a new attempt.
        if prec is not None and opz.get("riavvio"):
            tentativo = max(tentativo, prec.tentativo + 1)
        elif prec is not None:
            if prec.stato in ("attesa-ci", "concluso") and prec.tentativo >= tentativo:
                return f"{job_id}: già fatto ({prec.stato})"
            if prec.stato == "interrotto" and prec.tentativo >= tentativo:
                return f"{job_id}: fermato per il responsabile, nessun nuovo avvio"
            if prec.stato == "avviato" and prec.tentativo >= tentativo:
                tentativo = prec.tentativo + 1  # the previous run died: we hold the lock
            if prec.stato == "in-coda":
                # Quota, credential, disk: the marker already holds the number
                # of the next attempt (it skipped one before, F2 20/12/2026).
                tentativo = max(tentativo, prec.tentativo)
        riprendi = _da_riprendere(ch, job_id, agente)
        crashes = riprese(ch.marcatori, job_id)
        if crashes >= int(amb.cfg["limiti"]["riprese_massime"]) and not opz.get("riavvio"):
            _ferma(amb, ch, job_id, ruolo, giro, agente, prec.tentativo, ev.get("sha"), prec,
                   f"il lavoro è ripartito {crashes} volte senza finire")
            return f"{job_id}: fermato dopo {crashes} riprese"
        if "ferma" in ch.etichette | ch.etichette_pr:
            return f"{job_id}: la catena ha `ferma`, tocca al responsabile"
        if ch.in_decisione() and ruolo != "ripresa":
            return f"{job_id}: la catena aspetta una decisione"

        if ch.esecutore is None:
            raise Rifiuto(f"#{issue} non ha una sola etichetta agente:")
        atteso = ch.esecutore if ruolo in RUOLI_ESECUTORE or (ruolo == "smistamento" and giro) else ch.revisore
        if ruolo != "ripresa" and agente != atteso:
            raise Rifiuto(f"{ruolo} spetta a {atteso}, non a {agente}")

        pausa = amb.stato.pausa()
        if pausa:
            righe = [f"macchina in pausa dal {pausa['da'][:16].replace('T', ' ')} UTC"
                     + (f": {pausa['motivo']}" if pausa.get("motivo") else "")]
            _in_coda(amb, ev, ch, job_id, tentativo, prec, "la pausa della macchina",
                     "macchina in pausa", righe)
            return f"{job_id}: macchina in pausa, in attesa"

        if ruolo in RUOLI_CON_PUNTATORE and agente == ch.esecutore:
            motivi = puntatore.attese(amb.gh, rcfg, repo, ch.testo)
            if motivi:
                _in_coda(amb, ev, ch, job_id, tentativo, prec, "il puntatore del sottomodulo",
                         "aspetta il puntatore", motivi)
                return f"{job_id}: aspetta il puntatore ({'; '.join(motivi)})"

        ora = amb.ora()
        fino, bloccata = amb.stato.sospeso_fino(agente, ora), amb.stato.credenziale_bloccata(agente)
        if fino or bloccata:
            righe = [f"accesso di {agente} da rifare sulla VM (docs/MACCHINA.md, «Accessi»)"] if bloccata else []
            if fino:
                righe.append(f"quota di {agente} finita: ripresa prevista dopo {fino.isoformat(timespec='minutes')}")
            _in_coda(amb, ev, ch, job_id, tentativo, prec, f"{agente} sospeso", f"{agente} è sospeso", righe)
            return f"{job_id}: {agente} sospeso, in attesa"
        catene_dir = pathlib.Path(amb.cfg["percorsi"]["catene"])
        if (amb.spazio_libero_gb(catene_dir) < float(amb.cfg["limiti"]["spazio_minimo_gb"])
                or guasti.acceso("disco-pieno")):
            _in_coda(amb, ev, ch, job_id, tentativo, prec, "spazio su disco", "poco spazio su disco", [])
            amb.notifica("Disco quasi pieno", f"{catene_dir}: il lavoro {job_id} aspetta")
            return f"{job_id}: spazio insufficiente, in attesa"

        fascia = amb.modelli.fascia_della_issue(ch.etichette, ch.testo)
        # The references have a row of their own in modelli.toml.
        tabella = "riferimenti" if ruolo == "esecuzione" and "riferimenti" in ch.etichette else ruolo
        richiesta = None
        if opz.get("impegno") or opz.get("modello"):
            richiesta = configurazione.Scelta(opz.get("modello", ""), opz.get("impegno", ""),
                                              "escalation" if opz.get("escalation") else "evento")
        scelta = amb.modelli.scegli(agente, tabella, fascia, richiesta)
        # Read before the marker: a read that fails after it would leave the
        # job "avviato", and «Salute» would wait for the limit of the role.
        smistamento = ""
        if rcfg.get("smistamento") and ruolo != "smistamento":
            smistamento = "attivo" if _tipo_smistamento(amb, ch, ruolo, giro, agente) else "finito"

        pr = ch.pr
        if ruolo in RUOLI_SU_PR and (not pr or pr["number"] != ev["pr"]):
            pr = amb.gh.call("GET", f"/repos/{repo}/pulls/{ev['pr']}")
        sha_inizio = pr["head"]["sha"] if pr else None
        sha_base = _sha_di_partenza(ch.marcatori, job_id, sha_inizio)
        posto = pr["number"] if pr else issue
        marker = protocollo.Marcatore(
            id=job_id, catena=f"{repo}#{issue}", pr=pr["number"] if pr else None, ruolo=ruolo,
            giro=giro, agente=agente, esecutore=ch.esecutore, sha=sha_inizio,
            stato="avviato", tentativo=tentativo)
        scrivi(amb, posto, repo, marker, f"avvio {ruolo} (giro {giro}) con {agente}",
               [f"{scelta.modello}, impegno {scelta.impegno} ({scelta.origine})",
                f"tentativo {tentativo}" + (f"; motivo: {ev['motivo']}" if ev.get("motivo") else "")],
               prec)
        prec = marker
        guasti.punto("dopo-avviato")
        amb.aggiorna_stato(f"avvio di {ruolo} su #{issue} ({agente})")

        # R7: Codex sessions share one login file (auth.json); see macchina.toml.
        lock_codex = (amb.stato.posto("codex", amb.cfg["limiti"].get("codex_sessioni", 1))
                      if agente == "codex" else _nessun_blocco())
        with lock_codex:
            prompt = testi.prompt(
                ruolo, issue=issue, repo=repo, pr=pr["number"] if pr else "", giro=giro,
                agente=agente.capitalize(), sha=ev.get("sha") or sha_inizio or "",
                motivo=ev.get("motivo", ""), massimo=amb.cfg["limiti"]["correzioni_ci_massime"],
                preverifica=rcfg["preverifica"], modello=scelta.modello, impegno=scelta.impegno,
                descrizione=(pr or {}).get("body") or "", smistamento=smistamento,
                diretto=bool(rcfg.get("caso_diretto")) and not ch.correzione,
                esecutore=ch.esecutore.capitalize(), anticipata=bool(opz.get("anticipata")),
                scrive=agente == ch.esecutore, minuti=amb.cfg["limiti"]["minuti"][ruolo])
            lav = agenti.Lavoro(
                agente=agente, repo=repo,
                clone=str(catene_dir / agente / f"{repo.replace('/', '__')}-{issue}"),
                ramo=pr["head"]["ref"] if pr else None,
                ramo_principale=rcfg.get("ramo_principale", "main"),
                prompt=prompt, scelta=scelta, sessione=str(uuid.uuid4()),
                minuti=int(amb.cfg["limiti"]["minuti"][ruolo]),
                cpu=amb.cfg["limiti"]["cpu"], memoria=amb.cfg["limiti"]["memoria"],
                riprendi=riprendi)
            log = None
            if amb.registri:
                amb.registri.mkdir(parents=True, exist_ok=True)
                log = (amb.registri / f"{repo.replace('/', '__')}-{job_id}-t{tentativo}.jsonl").open("w")
            try:
                lettura = amb.avvia(lav, amb.token_agenti(agente), log)
            finally:
                if log:
                    log.close()
        guasti.punto("dopo-agente")
        if guasti.acceso("quota-finta"):
            lettura.quota = True
        if guasti.acceso("credenziale-finta"):
            lettura.credenziale = True

        return _dopo(amb, ev, ch, marker, prec, scelta, lettura, sha_inizio, ora, sha_base)


def _in_coda(amb: Ambiente, ev: dict, ch: catena_mod.Catena, job_id: str, tentativo: int,
             prec: Optional[protocollo.Marcatore], attesa: str, titolo: str, righe: list[str]) -> None:
    """Queue a job that cannot start now, and say so on GitHub. No attempt is used.

    One entry in the queue and one comment per job, however many events ask
    for it: avvia.sh, liberati.yml and `/riavvia` send different reasons. The
    entry loses ``riavvio``: once the job has run, a leftover copy with it
    would run it again.
    """
    if prec is not None and prec.stato == "in-coda":
        tentativo = prec.tentativo
    if not any(e["evento"]["repo"] == ch.repo and id_evento(e["evento"]) == job_id
               for e in amb.stato.in_attesa()):
        opz = {k: v for k, v in (ev.get("opzioni") or {}).items() if k != "riavvio"}
        amb.stato.metti_in_attesa(dict(ev, opzioni=dict(opz, tentativo=tentativo)), attesa)
    marker = protocollo.Marcatore(
        id=job_id, catena=f"{ch.repo}#{ch.issue}", pr=ch.numero_pr, ruolo=ev["ruolo"],
        giro=ev["giro"], agente=ev["agente"], esecutore=ch.esecutore,
        sha=ch.pr["head"]["sha"] if ch.pr else None, stato="in-coda", tentativo=tentativo)
    scrivi(amb, ch.numero_pr or ch.issue, ch.repo, marker, f"{titolo}, nessun agente avviato",
           righe + ["Parte da solo al primo controllo «Salute» dopo che la condizione è soddisfatta."], prec)


def _id_dopo_smistamento(issue: int) -> str:
    return f"{issue}-esecuzione-dopo-smistamento"


def _tipo_smistamento(amb: Ambiente, ch: catena_mod.Catena, ruolo: str, giro: int,
                      agente: str) -> Optional[str]:
    """The triage that a [decisione] of this job would get, or None when it goes
    to the owner: at most one per kind and chain, none at round 3, where a new
    [bloccante] stops the chain anyway."""
    if not amb.repo_cfg(ch.repo).get("smistamento"):
        return None
    if ruolo == "revisione":
        kind = "revisione" if giro < 3 else None
    else:
        kind = "arresto" if ruolo in RUOLI_ESECUTORE and agente == ch.esecutore else None
    if kind and kind in catena_mod.smistamenti_fatti(amb.gh, ch, amb.autore):
        return None
    return kind


def _riga_ripresa(ch: catena_mod.Catena) -> str:
    return (f"Per riprendere scrivi **nella issue #{ch.issue}**, con @ davanti: "
            f"`{ch.esecutore} Decisione del responsabile: …`")


def _al_responsabile(amb: Ambiente, ch: catena_mod.Catena, marker: protocollo.Marcatore, prec,
                     righe: list, titolo: str) -> None:
    """Points still open after the triage, or that cannot have one."""
    for n in {ch.issue, ch.numero_pr} - {None}:
        amb.gh.aggiungi_etichetta(ch.repo, n, "decisione")
    scrivi(amb, ch.numero_pr or ch.issue, ch.repo, marker.con(stato="concluso", pr=ch.numero_pr), titolo,
           righe + [_riga_ripresa(ch)], prec)
    amb.notifica("Serve una decisione", f"{ch.repo}#{ch.numero_pr or ch.issue}")


RIPRESA = re.compile(r"^\s*\**\s*Ripresa dopo la decisione", re.MULTILINE)


def riprese(marcatori, job_id: str) -> int:
    """Consecutive crashed runs of a job: trailing "avviato" markers."""
    count = 0
    for m in reversed([m for m in marcatori if m.id == job_id]):
        if m.stato != "avviato":
            break
        count += 1
    return count


def _sha_di_partenza(marcatori, job_id: str, sha: Optional[str]) -> Optional[str]:
    """The head of the pull request before the first attempt of a job that is
    not finished yet: a new commit counts from there.

    An attempt that crashed (G2, F2), was suspended (G15, F3) or was incomplete
    may have published everything already, and the next one, also when the owner
    asked for it, has nothing to add. ``sha`` is the head now.
    """
    for m in reversed([m for m in marcatori if m.id == job_id]):
        if m.stato in ("attesa-ci", "concluso"):
            break
        if m.stato in ("avviato", "in-coda"):
            sha = m.sha
    return sha


def _da_riprendere(ch: catena_mod.Catena, job_id: str, agente: str) -> bool:
    """Whether the clone of the agent may hold unfinished work of this very job.

    Only when the last transition of the chain is of this job, started and not
    finished: after any other job the files in the clone are old. A reviewer
    writes no files, so its clone always starts clean.
    """
    last = ch.marcatori[-1] if ch.marcatori else None
    return (agente == ch.esecutore and last is not None and last.id == job_id
            and last.stato in ("avviato", "interrotto", "in-coda") and bool(ch.avvii(job_id)))


class _nessun_blocco:
    def __enter__(self):
        return True

    def __exit__(self, *exc):
        return False


def _ferma(amb: Ambiente, ch: catena_mod.Catena, job_id: str, ruolo: str, giro: int, agente: str,
           tentativo: int, sha: Optional[str], prec, motivo: str, righe: Optional[list] = None) -> None:
    posto = ch.numero_pr or ch.issue
    marker = protocollo.Marcatore(
        id=job_id, catena=f"{ch.repo}#{ch.issue}", pr=ch.numero_pr, ruolo=ruolo, giro=giro,
        agente=agente, esecutore=ch.esecutore or agente, sha=sha, stato="interrotto",
        tentativo=max(tentativo, 1))
    scrivi(amb, posto, ch.repo, marker, f"fermo: {motivo}",
           (righe or []) + ["Tocca al responsabile: guarda il registro della macchina, poi scrivi "
                            "`/riavvia` nella issue (anche dal telefono)."], prec)
    try:
        amb.gh.aggiungi_etichetta(ch.repo, posto, "ferma")
        amb.gh.togli_etichetta(ch.repo, posto, "AA-Presa in carico")
    except ErroreGitHub as exc:
        print(f"etichette non aggiornate: {exc}", file=sys.stderr)
    amb.notifica("Catena ferma", f"{ch.repo}#{posto}: {motivo}")


def _dopo(amb: Ambiente, ev: dict, ch0: catena_mod.Catena, marker: protocollo.Marcatore, prec,
          scelta: configurazione.Scelta, lettura: agenti.Lettura, sha_inizio: Optional[str],
          inizio: dt.datetime, sha_base: Optional[str]) -> str:
    repo, issue, ruolo, giro, agente = ev["repo"], ev["issue"], ev["ruolo"], ev["giro"], ev["agente"]
    opz = ev.get("opzioni") or {}
    riga = lettura.riga_modello()
    t = marker.tentativo

    # First read after the session, before any write: if GitHub went away
    # during the session, wait for it instead of crashing at once (G6, F2:
    # the marker stayed "avviato" and «Salute» sent the job again only after
    # the role limit + 30 minutes). Reads only; the chain lock stays held, and
    # the longest role + 15 stays under the 180 of lavoro.yml.
    dal = min([inizio.strftime("%Y-%m-%dT%H:%M:%SZ")] + ch0.avvii(marker.id))

    def rileggi() -> catena_mod.Catena:
        numero = ev.get("pr") or ch0.numero_pr
        if ruolo in RUOLI_CON_PUNTATORE and not ev.get("pr"):
            # The agent may have opened a correction instead of working on the
            # pull request of the package, if there was one.
            fix = catena_mod.correzione_aperta(amb.gh, repo, issue, amb.autore, dal)
            numero = fix["number"] if fix else numero
        return catena_mod.leggi(amb.gh, repo, issue, amb.autore, numero)
    ch = con_ripetizioni(
        rileggi, float(amb.cfg["limiti"].get("attesa_github_minuti", 15)), amb.ora, amb.dormi)

    # Quota and credentials suspend the agent; they are not a failed job (4.10).
    if lettura.quota:
        fino = stato_mod.ora_di_ripristino(lettura.riavvio_quota, amb.ora())
        amb.stato.sospendi(agente, fino, " / ".join(lettura.errori)[:300])
        amb.stato.metti_in_attesa(dict(ev, opzioni=dict(opz, tentativo=t + 1)), "quota")
        scrivi(amb, ch0.numero_pr or issue, repo, marker.con(stato="in-coda", tentativo=t + 1),
               f"quota di {agente} finita: il lavoro riparte da solo",
               [riga, f"ripresa prevista dopo {fino.isoformat(timespec='minutes')}"], prec)
        amb.notifica("Quota finita", f"{agente}: sospeso fino a {fino.isoformat(timespec='minutes')}")
        return f"{marker.id}: quota, sospeso"
    if lettura.credenziale:
        amb.stato.blocca_credenziale(agente, " / ".join(lettura.errori)[:300], amb.ora())
        amb.stato.metti_in_attesa(dict(ev, opzioni=dict(opz, tentativo=t + 1)), "credenziale")
        scrivi(amb, ch0.numero_pr or issue, repo, marker.con(stato="in-coda", tentativo=t + 1),
               f"accesso di {agente} da rifare: avvii sospesi",
               [riga, "Rifai l'accesso sulla VM (vedi docs/MACCHINA.md, «Accessi»)."], prec)
        amb.notifica("Accesso da rifare", f"{agente}: credenziale non valida, avvii sospesi")
        return f"{marker.id}: credenziale, sospeso"

    # Model and effort really used (P3).
    ok_model, ok_effort = lettura.modello_ok(), lettura.impegno_ok()
    policy = amb.cfg.get("modello_non_verificato", "ferma")
    if ok_model is False or ok_effort is False:
        _ferma(amb, ch0, marker.id, ruolo, giro, agente, t, sha_inizio, prec,
               "modello o impegno diversi da quelli richiesti", [riga])
        return f"{marker.id}: modello diverso"
    if lettura.scaduto:
        return _scaduto(amb, ev, ch, marker, prec, [riga])
    if (ok_model is None or ok_effort is None) and policy == "ferma":
        _ferma(amb, ch0, marker.id, ruolo, giro, agente, t, sha_inizio, prec,
               "modello o impegno non verificabili dal registro della sessione", [riga])
        return f"{marker.id}: modello non verificato"

    # Compare the outcome with GitHub (read above): the outcome is a hint, not a proof (4.6).
    esito = lettura.esito or {}
    stato_agente = esito.get("stato", "errore" if lettura.uscita else "incompleto")
    inizio_iso = inizio.strftime("%Y-%m-%dT%H:%M:%SZ")
    righe = [riga, f"esito dichiarato: {stato_agente}" + (f" ({esito.get('motivo')})" if esito.get("motivo") else "")]
    if lettura.errori:
        righe.append("errori: " + " / ".join(e[:120] for e in lettura.errori[:3]))

    smista = amb.repo_cfg(repo).get("smistamento")
    if stato_agente == "decisione" and not ch.in_decisione():
        if smista and ruolo in RUOLI_ESECUTORE and agente == ch.esecutore:
            if ch.arresto(amb.autore, dal) is None:
                return _incompleto(amb, ev, ch, marker, prec, scelta, righe,
                                   "esito «decisione» senza etichetta né commento con una [decisione]")
            if _tipo_smistamento(amb, ch, ruolo, giro, agente) is None:
                _al_responsabile(amb, ch, marker, prec, righe,
                                 f"{ruolo} fermo di nuovo su una [decisione]: tocca al responsabile")
                return f"{marker.id}: decisione, smistamento già fatto"
            amb.manda(evento(repo, issue, ch.numero_pr, "smistamento", 0, ch.revisore,
                             ch.pr["head"]["sha"] if ch.pr else None, f"{ruolo} fermo su una [decisione]"))
            guasti.punto("prima-transizione")
            scrivi(amb, ch.numero_pr or issue, repo, marker.con(stato="concluso", pr=ch.numero_pr),
                   f"{ruolo} fermo su una [decisione]: smistamento a {ch.revisore}", righe, prec)
            return f"{marker.id}: smistamento a {ch.revisore}"
        if not (smista and ruolo in ("revisione", "smistamento")):
            return _incompleto(amb, ev, ch, marker, prec, scelta, righe,
                               "esito «decisione» senza etichetta `decisione`")
    if ch.in_decisione():
        if ruolo == "smistamento":
            # The executor resumes, also when the reviewer wrote the report.
            righe.append(_riga_ripresa(ch))
        scrivi(amb, ch.numero_pr or issue, repo, marker.con(stato="concluso", pr=ch.numero_pr),
               f"{ruolo} fermo per una decisione del responsabile", righe, prec)
        return f"{marker.id}: decisione"

    if ruolo == "ripresa" and agente == ch.revisore:
        # The reviewer resumes after a decision with one comment (AGENTS.md).
        comment = next((c for c in reversed(ch.commenti_pr + ch.commenti_issue)
                        if RIPRESA.search(c.get("body") or "") and c.get("created_at", "") >= inizio_iso), None)
        if comment is None:
            return _incompleto(amb, ev, ch, marker, prec, scelta, righe,
                               "nessun commento «Ripresa dopo la decisione»")
        counts = catena_mod.conta_classi(comment["body"])
        if counts["bloccante"] and ch.pr:
            # A resume comes with round 0 (decisione.yml): the corrections are
            # about the round that stopped, under an id of their own, because
            # that round may already have a finished correzioni job.
            fermo = giro or ch.giri_fatti()
            amb.manda(evento(repo, issue, ch.numero_pr, "correzioni", fermo, ch.esecutore,
                             ch.pr["head"]["sha"], f"ripresa dopo la decisione, giro {fermo}",
                             id=f"{marker.id}-correzioni"))
            guasti.punto("prima-transizione")
            scrivi(amb, ch.numero_pr, repo, marker.con(stato="concluso", pr=ch.numero_pr),
                   f"ripresa del revisore: correzioni a {ch.esecutore}", righe, prec)
            return f"{marker.id}: correzioni dopo la ripresa"
        if ch.pr:
            amb.gh.aggiungi_etichetta(repo, ch.numero_pr, "pronta")
        scrivi(amb, ch.numero_pr or issue, repo, marker.con(stato="concluso", pr=ch.numero_pr),
               "ripresa del revisore senza [bloccante]: `pronta`", righe, prec)
        return f"{marker.id}: pronta dopo la ripresa"

    if ruolo == "smistamento":
        comment = ch.smistamento(agente, amb.autore, dal)
        counts = catena_mod.conta_classi(comment["body"]) if comment else {}
        if not sum(counts.values()):
            return _incompleto(amb, ev, ch, marker, prec, scelta, righe,
                               f"nessun commento «Smistamento di {agente.capitalize()}»" if comment is None
                               else "nello smistamento nessun punto comincia con la sua classe")
        righe.append(f"smistamento: {counts['bloccante']} [bloccante], {counts['decisione']} [decisione], "
                     f"{counts['facoltativa']} [facoltativa]")
        if counts["decisione"] or stato_agente == "decisione":
            _al_responsabile(amb, ch, marker, prec, righe, "smistamento: resta una decisione del responsabile")
            return f"{marker.id}: decisione dopo lo smistamento"
        if not giro:
            # Like avvia.sh, without the pull request: the run finds it.
            amb.manda(evento(repo, issue, None, "esecuzione", 0, ch.esecutore, None,
                             f"Smistamento: applica le regole del commento «Smistamento di {agente.capitalize()}», e le "
                             "[bloccante] ancora aperte dell'ultima revisione, se ce ne sono.",
                             id=_id_dopo_smistamento(issue)))
            guasti.punto("prima-transizione")
            scrivi(amb, ch.numero_pr or issue, repo, marker.con(stato="concluso", pr=ch.numero_pr),
                   f"smistamento senza [decisione]: riparte {ch.esecutore}", righe, prec)
            return f"{marker.id}: riparte {ch.esecutore}"
        # The executor has also corrected: the CI and the next round follow.

    if ruolo in RUOLI_ESECUTORE or ruolo == "smistamento":
        if not ch.pr and "pronta" in ch.etichette and stato_agente == "finito":
            # A review of the interfaces ends with a report in the issue and no
            # pull request (docs/agenti/catena.md, "Fine del lavoro").
            scrivi(amb, issue, repo, marker.con(stato="concluso"),
                   f"{ruolo} finito senza pull request: `pronta` sulla issue", righe, prec)
            amb.notifica("Issue pronta", f"{repo}#{issue}")
            return f"{marker.id}: pronta senza pull request"
        if not ch.pr:
            return _incompleto(amb, ev, ch, marker, prec, scelta, righe, "nessuna pull request aperta")
        head = ch.pr["head"]["sha"]
        titolo = f"{ruolo} pubblicato, attendo la CI di {head[:7]}"
        if head == sha_base:
            senza_commit = (ruolo in ("correzioni", "smistamento", "ripresa")
                            or marker.id == _id_dopo_smistamento(issue))
            if not senza_commit or stato_agente != "finito":
                return _incompleto(amb, ev, ch, marker, prec, scelta, righe, "nessun commit nuovo pubblicato")
            # A blocker fixed outside the code (title or description of the
            # pull request, labels) needs no commit: the same commit goes back
            # to review, through its CI as usual (F3, night 1: #87). Likewise a
            # decision of the owner that changes only issues (solid-space#548).
            titolo = f"{ruolo} senza commit nuovo: di nuovo in revisione {head[:7]}, dopo la sua CI"
        elif stato_agente != "finito":
            # Half a job never goes to review, even when its CI is green.
            return _incompleto(amb, ev, ch, marker, prec, scelta, righe,
                               f"lavoro non finito, con commit già pubblicati (ora {head[:7]})")
        elif esito.get("sha") and esito["sha"] != head:
            righe.append(f"lo SHA dichiarato ({esito['sha'][:7]}) non è l'ultimo della PR ({head[:7]}): vale quello della PR")
        nuovo = marker.con(stato="attesa-ci", pr=ch.numero_pr, sha=head)
        scrivi(amb, ch.numero_pr, repo, nuovo, titolo, righe, prec)
        # The CI may have finished before the marker existed: look now (4.7).
        from . import ci
        ci.gestisci(amb, {"repo": repo, "issue": issue, "sha": head, "pr": ch.numero_pr, "evento": "dopo-il-lavoro"},
                    bloccato=True)
        return f"{marker.id}: attesa CI {head[:7]}"

    if ruolo == "revisione":
        comment = ch.revisione(agente, giro, inizio_iso)
        if comment is None:
            return _incompleto(amb, ev, ch, marker, prec, scelta, righe,
                               f"nessun commento «Revisione di {agente.capitalize()}» del giro {giro}")
        counts = catena_mod.conta_classi(comment["body"])
        righe.append(f"verbale: {counts['bloccante']} [bloccante], {counts['decisione']} [decisione], "
                     f"{counts['facoltativa']} [facoltativa]")
        if stato_agente == "decisione" and not counts["decisione"] and not (counts["bloccante"] and giro >= 3):
            return _incompleto(amb, ev, ch, marker, prec, scelta, righe,
                               "esito «decisione» senza etichetta né segnalazione [decisione]")
        if counts["decisione"] and _tipo_smistamento(amb, ch, ruolo, giro, agente):
            amb.manda(evento(repo, issue, ch.numero_pr, "smistamento", giro, ch.esecutore,
                             ch.pr["head"]["sha"], f"giro {giro}: {counts['decisione']} [decisione]"))
            guasti.punto("prima-transizione")
            scrivi(amb, ch.numero_pr, repo, marker.con(stato="concluso"),
                   f"revisione giro {giro}: smistamento a {ch.esecutore}", righe, prec)
            return f"{marker.id}: smistamento a {ch.esecutore}"
        if counts["decisione"] or (counts["bloccante"] and giro >= 3):
            if not ch.in_decisione():
                amb.gh.aggiungi_etichetta(repo, issue, "decisione")
                amb.gh.aggiungi_etichetta(repo, ch.numero_pr, "decisione")
            scrivi(amb, ch.numero_pr, repo, marker.con(stato="concluso"),
                   "revisione con decisione: tocca al responsabile", righe, prec)
            return f"{marker.id}: decisione dalla revisione"
        if counts["bloccante"]:
            nxt = evento(repo, issue, ch.numero_pr, "correzioni", giro, ch.esecutore,
                         ch.pr["head"]["sha"], f"giro {giro}: {counts['bloccante']} [bloccante]")
            amb.manda(nxt)
            guasti.punto("prima-transizione")
            scrivi(amb, ch.numero_pr, repo, marker.con(stato="concluso"),
                   f"revisione giro {giro}: correzioni a {ch.esecutore}", righe, prec)
            return f"{marker.id}: correzioni a {ch.esecutore}"
        if ch.pr["head"]["sha"] != sha_inizio:
            # A push arrived during the review: the report is about an older
            # state, so `pronta` would cover commits nobody reviewed (4.8).
            nxt = evento(repo, issue, ch.numero_pr, "revisione", giro + 1, agente,
                         ch.pr["head"]["sha"], f"commit nuovo durante la revisione del giro {giro}")
            amb.manda(nxt)
            guasti.punto("prima-transizione")
            scrivi(amb, ch.numero_pr, repo, marker.con(stato="concluso"),
                   f"revisione giro {giro} superata da un push: nuovo giro {giro + 1}",
                   righe + [f"rivisto {sha_inizio[:7] if sha_inizio else '?'}, ora in testa "
                            f"{ch.pr['head']['sha'][:7]}"], prec)
            return f"{marker.id}: push durante la revisione, giro {giro + 1}"
        rcfg = amb.repo_cfg(repo)
        if rcfg.get("revisione_subito"):
            # The review may have started before the end of the CI (ci.py):
            # `pronta` only on a green commit. Otherwise the review takes the
            # wait for the CI over, and ci.py goes on from there: `pronta` when
            # it is green, a correction to the executor when it is red.
            from . import ci
            head = ch.pr["head"]["sha"]
            if ci.valuta(amb, repo, head, rcfg).stato != "verde":
                if "pronta" in ch.etichette_pr:
                    amb.gh.togli_etichetta(repo, ch.numero_pr, "pronta")
                scrivi(amb, ch.numero_pr, repo, marker.con(stato="attesa-ci", sha=head),
                       f"revisione giro {giro} senza [bloccante]: `pronta` quando la CI di {head[:7]} è verde",
                       righe, prec)
                ci.gestisci(amb, {"repo": repo, "issue": issue, "sha": head, "pr": ch.numero_pr,
                                  "evento": "dopo-il-lavoro"}, bloccato=True)
                return f"{marker.id}: senza [bloccante], attesa CI {head[:7]}"
        amb.gh.aggiungi_etichetta(repo, ch.numero_pr, "pronta")
        scrivi(amb, ch.numero_pr, repo, marker.con(stato="concluso"),
               f"revisione giro {giro} senza [bloccante]: `pronta`", righe, prec)
        amb.notifica("PR pronta", f"{repo}#{ch.numero_pr} (issue #{issue})")
        return f"{marker.id}: pronta"

    if ruolo == "analisi":
        comment = ch.analisi(agente, inizio_iso)
        if comment is None:
            return _incompleto(amb, ev, ch, marker, prec, scelta, righe,
                               f"nessun commento «Analisi di {agente.capitalize()}»")
        if (amb.repo_cfg(repo).get("caso_diretto") and not ch.correzione
                and catena_mod.DIRETTO.search(comment["body"])):
            # One attempt only: a CI still red finds the analysis in the chain
            # and stops (ci.py).
            k = int(amb.cfg["limiti"]["correzioni_ci_massime"]) + 1
            amb.manda(evento(repo, issue, ch.numero_pr, "correzioni-ci", k, ch.esecutore,
                             ch.pr["head"]["sha"], f"applica l'analisi di {agente.capitalize()}"))
            guasti.punto("prima-transizione")
            scrivi(amb, ch.numero_pr, repo, marker.con(stato="concluso"),
                   f"analisi scritta, caso diretto: ultima correzione a {ch.esecutore}", righe, prec)
            return f"{marker.id}: caso diretto, correzione {k}"
        _ferma(amb, ch, marker.id, ruolo, giro, agente, t, ch.pr["head"]["sha"], prec,
               "la CI non passa: l'analisi è scritta, decide il responsabile", righe)
        return f"{marker.id}: analisi scritta"

    raise Rifiuto(f"ruolo non gestito: {ruolo}")


def _scaduto(amb: Ambiente, ev: dict, ch: catena_mod.Catena, marker: protocollo.Marcatore, prec,
             righe: list) -> str:
    """The job reached the time limit of its role.

    The executor goes on by itself from the files it left, with the same effort
    (a higher one is slower), up to ``prosegui_massimi`` times. A reviewer has
    nothing to go on from: it stops for the owner.
    """
    opz = ev.get("opzioni") or {}
    minuti = amb.cfg["limiti"]["minuti"][ev["ruolo"]]
    fatti = int(opz.get("prosegue") or 0)
    motivo = f"tempo scaduto ({minuti} minuti)"
    if ev["agente"] == ch.esecutore:
        righe = righe + ["il lavoro non pubblicato resta nel clone: il prossimo tentativo riparte da lì"]
        if fatti < int(amb.cfg["limiti"].get("prosegui_massimi", 0)):
            opz = {k: v for k, v in opz.items() if k != "riavvio"}
            amb.manda(dict(ev, opzioni=dict(opz, prosegue=fatti + 1, tentativo=marker.tentativo + 1)))
            guasti.punto("prima-transizione")
            scrivi(amb, ch.numero_pr or ch.issue, ch.repo, marker.con(stato="interrotto", pr=ch.numero_pr),
                   f"{ev['ruolo']}: {motivo}, continua da dove era", righe, prec)
            return f"{marker.id}: tempo scaduto, continua"
    _ferma(amb, ch, marker.id, ev["ruolo"], ev["giro"], ev["agente"], marker.tentativo,
           ch.pr["head"]["sha"] if ch.pr else None, prec, motivo, righe)
    return f"{marker.id}: fermo ({motivo})"


def _incompleto(amb: Ambiente, ev: dict, ch: catena_mod.Catena, marker: protocollo.Marcatore, prec,
                scelta: configurazione.Scelta, righe: list, motivo: str) -> str:
    """Technical incompleteness: one more attempt with a higher effort (R5, D11)."""
    opz = ev.get("opzioni") or {}
    righe = righe + [f"incompleto: {motivo}"]
    higher = None if opz.get("escalation") else amb.modelli.un_gradino_sopra(ev["agente"], scelta.impegno)
    if higher:
        nxt = dict(ev, opzioni=dict(opz, impegno=higher, modello=scelta.modello,
                                    escalation=1, tentativo=marker.tentativo + 1))
        amb.manda(nxt)
        guasti.punto("prima-transizione")
        scrivi(amb, ch.numero_pr or ch.issue, ch.repo, marker.con(stato="interrotto", pr=ch.numero_pr),
               f"{ev['ruolo']} incompleto: nuovo tentativo con impegno {higher}", righe, prec)
        return f"{marker.id}: escalation a {higher}"
    _ferma(amb, ch, marker.id, ev["ruolo"], ev["giro"], ev["agente"], marker.tentativo,
           ch.pr["head"]["sha"] if ch.pr else None, prec, f"{ev['ruolo']} incompleto: {motivo}", righe)
    return f"{marker.id}: fermo ({motivo})"
