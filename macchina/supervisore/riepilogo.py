"""Summaries at 7:00 and 19:00, Rome time (tecnigrafo#1174, 4.11)."""

from __future__ import annotations

import json
import pathlib
import re
from zoneinfo import ZoneInfo

from .lavoro import Ambiente

RIGA = re.compile(r"`([^`]*Decisione del responsabile:[^`]*)`")


def e_ora(amb: Ambiente, forza: bool = False) -> bool:
    """The workflow runs at two UTC hours to cover summer time; only one sends."""
    if forza:
        return True
    tz = ZoneInfo(amb.cfg["notifiche"].get("fuso", "Europe/Rome"))
    return amb.ora().astimezone(tz).hour in amb.cfg["notifiche"].get("ore_riepilogo", [7, 19])


def componi(amb: Ambiente, salute: dict) -> str:
    lines: list[str] = []
    decisions, ready, stopped, conflicts = [], [], [], []
    for repo in amb.cfg["repository"]:
        for item in amb.gh.pages(f"/repos/{repo}/issues?state=open"):
            labels = {l["name"] for l in item["labels"]}
            ref = f"{repo.split('/')[1]}#{item['number']}"
            if "decisione" in labels:
                line = ""
                for c in reversed(amb.gh.commenti(repo, item["number"])):
                    m = RIGA.search(c.get("body") or "")
                    if m:
                        line = m.group(1)
                        break
                decisions.append(f"{ref} {item['title'][:60]}" + (f"\n    riga: {line}" if line else ""))
            if "ferma" in labels:
                stopped.append(f"{ref} {item['title'][:60]}")
            if "pull_request" in item and "pronta" in labels:
                pr = amb.gh.call("GET", f"/repos/{repo}/pulls/{item['number']}")
                state = pr.get("mergeable_state", "?")
                ready.append(f"{ref} {item['title'][:60]} ({pr['head']['sha'][:7]}, {state})")
                if state == "dirty":
                    conflicts.append(ref)
    lines.append(f"Decisioni in attesa: {len(decisions)}")
    lines += [f"  - {d}" for d in decisions]
    lines.append(f"Pronte da unire: {len(ready)}")
    lines += [f"  - {r}" for r in ready]
    if conflicts:
        lines.append(f"In conflitto con main: {', '.join(conflicts)}")
    lines.append(f"Catene ferme: {len(stopped)}")
    lines += [f"  - {s}" for s in stopped]
    quota = salute.get("quota") or {}
    if quota:
        lines.append("Quota: " + "; ".join(f"{a} sospeso fino a {v['fino'][:16]}" for a, v in quota.items()))
    cred = salute.get("credenziali") or {}
    bad = [a for a, v in cred.items() if not v.get("ok")]
    if bad:
        lines.append("Accessi da rifare: " + ", ".join(bad))
    waiting = salute.get("in_attesa") or []
    pausa = amb.stato.pausa()
    if pausa:
        lines.append(f"MACCHINA IN PAUSA dal {pausa['da'][:16].replace('T', ' ')} UTC"
                     + (f" ({pausa['motivo']})" if pausa.get("motivo") else "")
                     + ": riparte con `supervisore pausa off`")
    if waiting:
        lines.append(f"Lavori in coda (pausa, quota, accessi, disco o puntatore): {len(waiting)}")
    if "spazio_gb" in salute:
        lines.append(f"Spazio libero: {salute['spazio_gb']} GB")
    return "\n".join(lines)


def leggi_salute(cartella: pathlib.Path) -> dict:
    try:
        return json.loads((cartella / "salute.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
