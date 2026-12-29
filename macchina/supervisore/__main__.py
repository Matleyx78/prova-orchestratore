"""Entry point: python3 -m supervisore <comando>.

Commands (run as user ``supervisore``, through bin/supervisore):
  lavoro      one job; the event JSON on stdin (lavoro.yml)
  ci          a CI run finished; the event JSON on stdin (ci-finita.yml)
  salute      checks and reconciliation (salute.yml)
  riepilogo   summary, sent only at the configured hours (riepilogo.yml);
              --forza to send anyway
  stato       rewrite the issue «Stato della macchina» now
  pausa       on [reason] | off | stato: new jobs wait in the queue (pausa.py)
  controlla   offline check of configuration and models (installa, F0)
"""

from __future__ import annotations

import json
import pathlib
import sys

from . import agenti, configurazione, notifiche, pausa, riepilogo, salute, stato as stato_mod, vetrina
from .github import GitHub
from .lavoro import Ambiente, Rifiuto, esegui

TOKEN_SUPERVISORE = pathlib.Path("/etc/macchina/github-supervisore")
TOKEN_AGENTI = pathlib.Path("/etc/macchina/github-agenti")


def _vetrina(amb: Ambiente, origine: str, report: dict | None = None) -> None:
    """Rewrite «Stato della macchina»; an error here never fails the job."""
    try:
        cartella = pathlib.Path(amb.cfg["percorsi"]["stato"])
        vetrina.aggiorna(amb, report or riepilogo.leggi_salute(cartella), origine)
    except Exception as exc:  # noqa: BLE001
        print(f"stato della macchina non aggiornato: {exc}", file=sys.stderr)


def _ambiente() -> Ambiente:
    cfg = configurazione.carica()
    paths = cfg["percorsi"]
    gh = GitHub(TOKEN_SUPERVISORE.read_text(encoding="utf-8").strip())
    url = cfg["notifiche"].get("ntfy_url", "")
    amb = Ambiente(
        gh=gh, cfg=cfg, modelli=configurazione.Modelli.da_file(),
        stato=stato_mod.Stato(pathlib.Path(paths["stato"]), pathlib.Path(paths["blocchi"])),
        avvia=agenti.avvia,
        token_agenti=lambda agente: TOKEN_AGENTI.read_text(encoding="utf-8").strip(),
        notifica=lambda titolo, testo: notifiche.manda(url, titolo, testo),
        registri=pathlib.Path(paths["registri"]),
    )
    amb.aggiorna_stato = lambda origine: _vetrina(amb, origine)
    return amb


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    if cmd == "controlla":
        cfg = configurazione.carica()
        modelli = configurazione.Modelli.da_file()
        for agent in ("claude", "codex"):
            for band in ("leggera", "media", "forte"):
                print(agent, band, modelli.scegli(agent, "esecuzione", band))
            print(agent, "revisione", modelli.scegli(agent, "revisione", None))
        print("repository:", ", ".join(cfg["repository"]))
        return 0
    amb = _ambiente()
    if cmd in ("lavoro", "ci"):
        ev = json.loads(sys.stdin.read())
        try:
            if cmd == "lavoro":
                print(esegui(amb, ev))
            else:
                from . import ci
                print("\n".join(ci.gestisci(amb, ev)) or "nessuna PR per questo commit")
        except Rifiuto as exc:
            print(f"evento rifiutato: {exc}", file=sys.stderr)
            return 3
        finally:
            _vetrina(amb, f"fine di un evento «{cmd}»")
            print(f"richieste all'API: {amb.gh.richieste} ({amb.gh.non_modificate} non modificate)")
        return 0
    if cmd == "pausa":
        codice, righe, riparti = pausa.comando(amb.stato, argv[1:], amb.ora())
        print("\n".join(righe))
        if argv[1:2] == ["stato"] or not argv[1:] or codice:
            return codice
        if not riparti:
            _vetrina(amb, "pausa della macchina")
            return 0
        cmd = "salute"  # off with jobs in the queue: send them again now
    if cmd == "salute":
        # The timer and a start by hand may overlap: one check at a time.
        with amb.stato.blocco("salute", attendi=False) as libero:
            if not libero:
                print("un altro controllo «Salute» è in corso")
                return 0
            report = salute.controlla(amb, pulizia=salute.togli_build)
        salute.scrivi_rapporto(report, pathlib.Path(amb.cfg["percorsi"]["stato"]))
        _vetrina(amb, "controllo «Salute»", report)
        print(json.dumps(report, indent=1, ensure_ascii=False))
        return 0
    if cmd == "stato":
        _vetrina(amb, "a richiesta")
        return 0
    if cmd == "riepilogo":
        if not riepilogo.e_ora(amb, "--forza" in argv):
            print("non è l'ora del riepilogo")
            return 0
        text = riepilogo.componi(amb, riepilogo.leggi_salute(pathlib.Path(amb.cfg["percorsi"]["stato"])))
        print(text)
        notifiche.manda(amb.cfg["notifiche"].get("ntfy_url", ""), "Riepilogo della catena", text)
        return 0
    print(f"comando sconosciuto: {cmd}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
