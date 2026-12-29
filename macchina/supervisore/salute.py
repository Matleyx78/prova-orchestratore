"""Every 30 minutes: checks and reconciliation (the safety net, not the engine).

- jobs left "avviato" past their time limit, with no process alive: sent again
  (lavoro.py counts the restarts and stops after riprese_massime);
- jobs "attesa-ci" for which no ci-finita arrived: the CI is checked now;
- waiting jobs (quota, credential, disk, submodule pointer) that can start again;
- credentials and disk space, after removing the build folders of idle clones.
The result goes to /var/lib/macchina/salute.json for the summaries.
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import subprocess
from typing import Callable, Optional

from . import ci, guasti, panoramica, puntatore
from .github import ErroreGitHub
from .lavoro import RUOLI_CON_PUNTATORE, Ambiente, evento


_SALVATO = re.compile(r"^accesso salvato: (\S+)$", re.MULTILINE)


def credenziali(comando: Callable[[str], tuple[int, str]]) -> dict:
    out = {}
    for agent in ("claude", "codex"):
        code, text = comando(agent)
        match = _SALVATO.search(text)
        out[agent] = {"ok": code == 0, "testo": text.strip()[-300:],
                      "salvato": match.group(1) if match else None}
    return out


def _istante(testo: Optional[str]) -> Optional[dt.datetime]:
    try:
        return dt.datetime.fromisoformat(testo.replace("Z", "+00:00")) if testo else None
    except ValueError:
        return None


def accesso_rifatto(info: dict, blocco: dict) -> bool:
    """A blocked credential comes back only with a login saved after the block.

    The CLI status reads the local file: with a token revoked on the server it
    still says "ok" (F2, 20/12/2026), and unblocking on that alone loses one
    session every hour. accessi codex|claude rewrites the file; a revoked token
    leaves it as it was (4.9: blocked until a new login).
    """
    salvato, da = _istante(info.get("salvato")), _istante(blocco.get("da"))
    return bool(info.get("ok") and salvato and da and salvato > da)


def stato_credenziale(agent: str) -> tuple[int, str]:
    try:
        res = subprocess.run(["sudo", "-n", "/srv/macchina/bin/avvia-agente", agent, "--stato"],
                             capture_output=True, text=True, timeout=120)
        return res.returncode, res.stdout + res.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def togli_build(agent: str) -> tuple[int, str]:
    """The clones that lost an old build folder, one per line (dentro.py, pulisci)."""
    try:
        res = subprocess.run(["sudo", "-n", "/srv/macchina/bin/avvia-agente", agent, "--pulizia"],
                             capture_output=True, text=True, timeout=600)
        return res.returncode, res.stdout if res.returncode == 0 else res.stdout + res.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def _pulizia(report: dict, comando: Callable[[str], tuple[int, str]]) -> None:
    for agent in ("claude", "codex"):
        code, text = comando(agent)
        if code != 0:
            report["azioni"].append(f"pulizia delle build di {agent} non riuscita: {text.strip()[-200:]}")
        elif text.split():
            report["azioni"].append(f"build vecchie tolte ({agent}): {', '.join(text.split())}")


def _puntatore(amb: Ambiente, ev: dict) -> tuple[bool, list[str]]:
    """For a waiting job: is its issue closed, and what it still waits for (G19)."""
    rcfg = amb.cfg["repository"].get(ev["repo"]) or {}
    if ev["ruolo"] not in RUOLI_CON_PUNTATORE or not (rcfg.get("sottomodulo") or {}).get("repository"):
        return False, []
    try:
        item = amb.gh.call("GET", f"/repos/{ev['repo']}/issues/{ev['issue']}")
    except (ErroreGitHub, OSError) as exc:
        return False, [f"issue non letta ({exc})"]
    if item.get("state") == "closed":
        return True, []
    return False, puntatore.attese(amb.gh, rcfg, ev["repo"], item.get("body") or "")


def controlla(amb: Ambiente, cred: Optional[Callable[[str], tuple[int, str]]] = stato_credenziale,
              pulizia: Optional[Callable[[str], tuple[int, str]]] = None) -> dict:
    ora = amb.ora()
    report: dict = {"ora": ora.isoformat(timespec="minutes"), "azioni": [], "catene": []}
    minuti = amb.cfg["limiti"]["minuti"]

    for v in panoramica.leggi(amb):
        last, age, ch = v.ultimo, v.minuti or 0, v.catena
        if last is None:
            continue
        report["catene"].append({"catena": last.catena, "id": last.id, "stato": last.stato,
                                 "minuti": age, "etichette": sorted(v.etichette)})
        if "ferma" in v.etichette or ch.in_decisione():
            continue
        if last.stato == "avviato" and age > int(minuti.get(last.ruolo, 120)) + 30:
            with amb.stato.blocco(f"catena-{v.repo}-{v.issue}", attendi=False) as free:
                if not free:
                    continue  # a job is still running on this chain
            amb.manda(evento(v.repo, v.issue, last.pr, last.ruolo, last.giro, last.agente,
                             last.sha, "ripresa dopo un lavoro interrotto", id=last.id))
            report["azioni"].append(f"{last.catena}: {last.id} rimandato (avviato da {age} min)")
        elif last.stato == "attesa-ci" and age > 30 and last.sha and last.pr:
            res = ci.gestisci(amb, {"repo": v.repo, "sha": last.sha, "pr": last.pr, "evento": "salute"})
            report["azioni"].append(f"{last.catena}: CI controllata ({'; '.join(res)})")

    # Before the disk is measured: when it is full no session starts, so this is
    # the only place that can free it without the owner.
    if pulizia is not None:
        _pulizia(report, pulizia)

    # Waiting jobs. Below the minimum free space every job would only go back
    # in the queue (lavoro.py checks the disk before the agent), with one more
    # job and one more notification every 30 minutes (G11, F2): they wait here.
    catene_dir = pathlib.Path(amb.cfg["percorsi"]["catene"])
    spazio = amb.spazio_libero_gb(catene_dir)
    disco_ok = (spazio >= float(amb.cfg["limiti"]["spazio_minimo_gb"])
                and not guasti.acceso("disco-pieno"))

    # GitHub is read here, before taking the lock of the queue. A job queued
    # in between is not in the table: it waits for the next round.
    def chiave(ev: dict) -> str:
        return json.dumps(ev, sort_keys=True)
    puntatori = {chiave(e["evento"]): _puntatore(amb, e["evento"]) for e in amb.stato.in_attesa()}

    # In pause a job sent again would only go back in the queue, like below
    # the minimum free space.
    pausa = amb.stato.pausa()

    def ready(ev: dict) -> bool:
        a = ev.get("agente", "")
        chiusa, motivi = puntatori.get(chiave(ev), (False, ["non ancora guardato"]))
        return chiusa or (not pausa and disco_ok and not motivi and not amb.stato.sospeso_fino(a, ora)
                          and not amb.stato.credenziale_bloccata(a))
    for ev in amb.stato.prendi_in_attesa(ready):
        if puntatori[chiave(ev)][0]:
            # It can wait for days: the owner may have closed the issue.
            report["azioni"].append(f"tolto dalla coda, issue chiusa: {ev['repo']}#{ev['issue']} {ev['ruolo']}")
            continue
        amb.manda(ev)
        report["azioni"].append(f"rimandato dalla coda: {ev['repo']}#{ev['issue']} {ev['ruolo']}")
    for e in amb.stato.in_attesa():
        motivi = puntatori.get(chiave(e["evento"]), (False, []))[1]
        if motivi:
            report["azioni"].append(f"in coda per il puntatore: {e['evento']['repo']}#{e['evento']['issue']} "
                                    f"({'; '.join(motivi)})")
    if not disco_ok and amb.stato.in_attesa():
        report["azioni"].append(f"coda ferma: {spazio:.1f} GB liberi in {catene_dir}, "
                                f"sotto il minimo di {amb.cfg['limiti']['spazio_minimo_gb']} GB")

    if pausa:
        report["pausa"] = pausa
        report["azioni"].append(f"coda ferma: macchina in pausa dal {pausa['da'][:16].replace('T', ' ')} UTC"
                                f" ({len(amb.stato.in_attesa())} in coda)")

    if cred is not None:
        report["credenziali"] = credenziali(cred)
        for agent, info in report["credenziali"].items():
            blocco = amb.stato.credenziale_bloccata(agent)
            if blocco and accesso_rifatto(info, blocco):
                amb.stato.sblocca_credenziale(agent)
                report["azioni"].append(f"credenziale di {agent} di nuovo valida")
            elif blocco:
                info["ok"] = False
                report["azioni"].append(f"credenziale di {agent} ancora bloccata: accesso non rifatto dopo il blocco")
                amb.notifica("Accesso da rifare", f"{agent}: bloccato dal {blocco['da'][:16]}, "
                             f"rifai `sudo /srv/macchina/bin/accessi {agent}`")
            elif not info["ok"]:
                amb.notifica("Accesso da rifare", f"{agent}: {info['testo'][-120:]}")
    report["spazio_gb"] = round(spazio, 1)
    report["quota"] = amb.stato.quota()
    report["in_attesa"] = amb.stato.in_attesa()
    report["richieste_api"] = amb.gh.richieste
    return report


def scrivi_rapporto(report: dict, cartella: pathlib.Path) -> None:
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / "salute.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
