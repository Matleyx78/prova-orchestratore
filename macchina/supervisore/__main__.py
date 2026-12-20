"""Entry point: python3 -m supervisore <comando>.

Commands (run as user ``supervisore``, through bin/supervisore):
  lavoro      one job; the event JSON on stdin (lavoro.yml)
  ci          a CI run finished; the event JSON on stdin (ci-finita.yml)
  salute      checks and reconciliation (salute.yml)
  riepilogo   summary, sent only at the configured hours (riepilogo.yml);
              --forza to send anyway
  controlla   offline check of configuration and models (installa, F0)
"""

from __future__ import annotations

import json
import pathlib
import sys

from . import agenti, configurazione, notifiche, riepilogo, salute, stato as stato_mod
from .github import GitHub
from .lavoro import Ambiente, Rifiuto, esegui

TOKEN_SUPERVISORE = pathlib.Path("/etc/macchina/github-supervisore")
TOKEN_AGENTI = pathlib.Path("/etc/macchina/github-agenti")


def _ambiente() -> Ambiente:
    cfg = configurazione.carica()
    paths = cfg["percorsi"]
    gh = GitHub(TOKEN_SUPERVISORE.read_text(encoding="utf-8").strip())
    url = cfg["notifiche"].get("ntfy_url", "")
    return Ambiente(
        gh=gh, cfg=cfg, modelli=configurazione.Modelli.da_file(),
        stato=stato_mod.Stato(pathlib.Path(paths["stato"]), pathlib.Path(paths["blocchi"])),
        avvia=agenti.avvia,
        token_agenti=lambda agente: TOKEN_AGENTI.read_text(encoding="utf-8").strip(),
        notifica=lambda titolo, testo: notifiche.manda(url, titolo, testo),
        registri=pathlib.Path(paths["registri"]),
    )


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
            print(f"richieste all'API: {amb.gh.richieste} ({amb.gh.non_modificate} non modificate)")
        return 0
    if cmd == "salute":
        report = salute.controlla(amb)
        salute.scrivi_rapporto(report, pathlib.Path(amb.cfg["percorsi"]["stato"]))
        print(json.dumps(report, indent=1, ensure_ascii=False))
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
