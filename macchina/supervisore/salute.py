"""Every 30 minutes: checks and reconciliation (the safety net, not the engine).

- jobs left "avviato" past their time limit, with no process alive: sent again
  (lavoro.py counts the restarts and stops after riprese_massime);
- jobs "attesa-ci" for which no ci-finita arrived: the CI is checked now;
- waiting jobs (quota, credential, disk) that can start again;
- credentials and disk space.
The result goes to /var/lib/macchina/salute.json for the summaries.
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import shutil
import subprocess
from typing import Callable, Optional

from . import catena as catena_mod, ci, protocollo
from .lavoro import Ambiente, evento


def _eta(m_time: str, ora: dt.datetime) -> float:
    t = dt.datetime.fromisoformat(m_time.replace("Z", "+00:00"))
    return (ora - t).total_seconds() / 60


def credenziali(comando: Callable[[str], tuple[int, str]]) -> dict:
    out = {}
    for agent in ("claude", "codex"):
        code, text = comando(agent)
        out[agent] = {"ok": code == 0, "testo": text.strip()[-300:]}
    return out


def stato_credenziale(agent: str) -> tuple[int, str]:
    try:
        res = subprocess.run(["sudo", "-n", "/srv/macchina/bin/avvia-agente", agent, "--stato"],
                             capture_output=True, text=True, timeout=120)
        return res.returncode, res.stdout + res.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 1, str(exc)


def controlla(amb: Ambiente, cred: Optional[Callable[[str], tuple[int, str]]] = stato_credenziale) -> dict:
    ora = amb.ora()
    report: dict = {"ora": ora.isoformat(timespec="minutes"), "azioni": [], "catene": []}
    minuti = amb.cfg["limiti"]["minuti"]
    since = (ora - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")

    for repo in amb.cfg["repository"]:
        items = list(amb.gh.pages(f"/repos/{repo}/issues?state=open&since={since}"))
        for item in items:
            if "pull_request" in item:
                continue
            labels = {l["name"] for l in item["labels"]}
            if not any(l.startswith("agente:") for l in labels):
                continue
            ch = catena_mod.leggi(amb.gh, repo, item["number"], amb.autore)
            last = ch.ultimo()
            if last is None:
                continue
            c_time = _ultimo_tempo(ch, last)
            age = _eta(c_time, ora) if c_time else 0
            report["catene"].append({"catena": last.catena, "id": last.id, "stato": last.stato,
                                     "minuti": int(age), "etichette": sorted(labels | ch.etichette_pr)})
            if "ferma" in labels | ch.etichette_pr or ch.in_decisione():
                continue
            if last.stato == "avviato" and age > int(minuti.get(last.ruolo, 120)) + 30:
                with amb.stato.blocco(f"catena-{repo}-{item['number']}", attendi=False) as free:
                    if not free:
                        continue  # a job is still running on this chain
                amb.manda(evento(repo, item["number"], last.pr, last.ruolo, last.giro, last.agente,
                                 last.sha, "ripresa dopo un lavoro interrotto", id=last.id))
                report["azioni"].append(f"{last.catena}: {last.id} rimandato (avviato da {int(age)} min)")
            elif last.stato == "attesa-ci" and age > 30 and last.sha and last.pr:
                res = ci.gestisci(amb, {"repo": repo, "sha": last.sha, "pr": last.pr, "evento": "salute"})
                report["azioni"].append(f"{last.catena}: CI controllata ({'; '.join(res)})")

    # Waiting jobs.
    def ready(ev: dict) -> bool:
        a = ev.get("agente", "")
        return not amb.stato.sospeso_fino(a, ora) and not amb.stato.credenziale_bloccata(a)
    for ev in amb.stato.prendi_in_attesa(ready):
        amb.manda(ev)
        report["azioni"].append(f"rimandato dalla coda: {ev['repo']}#{ev['issue']} {ev['ruolo']}")

    if cred is not None:
        report["credenziali"] = credenziali(cred)
        for agent, info in report["credenziali"].items():
            if info["ok"] and amb.stato.credenziale_bloccata(agent):
                amb.stato.sblocca_credenziale(agent)
                report["azioni"].append(f"credenziale di {agent} di nuovo valida")
            elif not info["ok"]:
                amb.notifica("Accesso da rifare", f"{agent}: {info['testo'][-120:]}")
    catene_dir = pathlib.Path(amb.cfg["percorsi"]["catene"])
    report["spazio_gb"] = round(amb.spazio_libero_gb(catene_dir), 1)
    report["quota"] = amb.stato.quota()
    report["in_attesa"] = amb.stato.in_attesa()
    report["richieste_api"] = amb.gh.richieste
    return report


def _ultimo_tempo(ch: catena_mod.Catena, marker: protocollo.Marcatore) -> Optional[str]:
    text = marker.testo()
    for c in reversed(ch.commenti_issue + ch.commenti_pr):
        if text in (c.get("body") or ""):
            return c.get("created_at")
    return None


def scrivi_rapporto(report: dict, cartella: pathlib.Path) -> None:
    cartella.mkdir(parents=True, exist_ok=True)
    (cartella / "salute.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
