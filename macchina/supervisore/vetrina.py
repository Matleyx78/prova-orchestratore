"""The issue «Stato della macchina» in the private repository.

One issue, pinned by the owner, whose description the machine rewrites at
every start of a job, at the end of every job or CI event and at every health
check: who works on what and for how long, what waits for the CI, what is
queued, what waits for the owner, quota and logins. Editing a description
sends no notification, so it can change often; the owner opens it from the
GitHub app when he wants to know "what is happening now".
"""

from __future__ import annotations

import datetime as dt
from typing import Optional
from zoneinfo import ZoneInfo

from . import panoramica

TITOLO = "Stato della macchina"
SEGNO = "<!-- macchina: stato v1 -->"
MASSIMO = 60000  # GitHub limit for an issue body is 65536 characters

NOMI_RUOLO = {
    "esecuzione": "esecuzione", "revisione": "revisione giro {giro}",
    "correzioni": "correzioni del giro {giro}", "correzioni-ci": "correzione della CI ({giro})",
    "analisi": "analisi della CI", "ripresa": "ripresa dopo la decisione",
    "smistamento": "smistamento",
}


def durata(minuti: Optional[int]) -> str:
    if minuti is None:
        return "?"
    if minuti < 60:
        return f"{minuti} min"
    hours, mins = divmod(minuti, 60)
    if hours < 48:
        return f"{hours} h {mins} min" if mins else f"{hours} h"
    return f"{hours // 24} giorni"


def _ruolo(m) -> str:
    return NOMI_RUOLO.get(m.ruolo, m.ruolo).format(giro=m.giro)


def _link(v: panoramica.Voce) -> str:
    return f"[{v.ref}](https://github.com/{v.repo}/issues/{v.issue})"


def componi(amb, voci: list[panoramica.Voce], salute: dict, runner: dict, origine: str) -> str:
    tz = ZoneInfo(amb.cfg["notifiche"].get("fuso", "Europe/Rome"))
    now = amb.ora().astimezone(tz)
    lines = [SEGNO, f"**Aggiornato:** {now:%d/%m %H:%M} (ora di Roma), {origine}.", ""]
    pausa = amb.stato.pausa()
    if pausa:
        da = dt.datetime.fromisoformat(pausa["da"]).astimezone(tz)
        lines += [f"**Macchina in pausa** dal {da:%d/%m %H:%M}"
                  + (f" ({pausa['motivo']})" if pausa.get("motivo") else "")
                  + ": le sessioni in corso finiscono, i lavori nuovi aspettano in coda. "
                  "Per ripartire, sulla VM: `sudo -u supervisore /srv/macchina/bin/supervisore pausa off`.", ""]

    working = [v for v in voci if v.ultimo and v.ultimo.stato == "avviato"]
    lines.append("### In lavoro ora")
    if working:
        lines += ["| Catena | Che cosa | Agente | Da |", "|---|---|---|---|"]
        for v in sorted(working, key=lambda v: -(v.minuti or 0)):
            m = v.ultimo
            lines.append(f"| {_link(v)} {v.titolo[:50]} | {_ruolo(m)}"
                         f"{' (PR #' + str(m.pr) + ')' if m.pr else ''} | {m.agente} | {durata(v.minuti)} |")
    else:
        lines.append("Nessun agente al lavoro.")
    lines.append("")

    ci_wait = [v for v in voci if v.ultimo and v.ultimo.stato == "attesa-ci"]
    if ci_wait:
        lines += ["### Aspettano la CI", "| Catena | PR | Commit | Da |", "|---|---|---|---|"]
        for v in ci_wait:
            m = v.ultimo
            lines.append(f"| {_link(v)} | #{m.pr} | `{(m.sha or '?')[:7]}` | {durata(v.minuti)} |")
        lines.append("")

    lines.append("### In coda")
    queued, running = runner.get("in_coda"), runner.get("in_corso")
    if queued is None:
        lines.append("- sui runner: non letto")
    else:
        lines.append(f"- sui runner: {queued} job in coda, {running} in corso")
    waiting = amb.stato.in_attesa()
    for w in waiting:
        ev = w["evento"]
        lines.append(f"- {ev['repo'].split('/')[1]}#{ev['issue']} {ev['ruolo']} ({ev['agente']}): "
                     f"aspetta per {w['motivo']}")
    lines.append("")

    decisions = [v for v in voci if "decisione" in v.etichette]
    stopped = [v for v in voci if "ferma" in v.etichette]
    # Without a pull request: a review of the interfaces with nothing to decide.
    ready = [v for v in voci if "pronta" in (v.catena.etichette_pr if v.pr else v.etichette)]
    lines.append("### Aspettano te")
    if not (decisions or stopped or ready):
        lines.append("Niente.")
    for title, group, hint in (
            ("Decisioni", decisions, "commento «Decisione del responsabile» nella issue"),
            ("Ferme", stopped, "commento `/riavvia` nella issue"),
            ("Pronte da unire", ready, "senza PR: verbale da leggere, issue da chiudere" if any(
                not v.pr for v in ready) else "")):
        if group:
            refs = ", ".join(f"{_link(v)}" + (f" (PR #{v.pr})" if v.pr and title == "Pronte da unire" else "")
                             for v in group)
            lines.append(f"- **{title}** ({len(group)}): {refs}" + (f" — {hint}" if hint else ""))
    lines.append("")

    lines += ["### Agenti", "| Agente | Quota | Accesso |", "|---|---|---|"]
    ora = amb.ora()
    creds = (salute or {}).get("credenziali") or {}
    for agent in ("claude", "codex"):
        until = amb.stato.sospeso_fino(agent, ora)
        quota = f"sospeso fino alle {until.astimezone(tz):%H:%M}" if until else "ok"
        blocked = amb.stato.credenziale_bloccata(agent)
        if blocked:
            access = "da rifare"
        elif agent in creds:
            access = "ok" if creds[agent].get("ok") else "da rifare"
        else:
            access = "non controllato"
        lines.append(f"| {agent} | {quota} | {access} |")
    lines.append("")

    if salute:
        lines.append(f"Ultimo controllo «Salute»: {salute.get('ora', '?')[:16].replace('T', ' ')} UTC"
                     + (f"; spazio libero {salute['spazio_gb']} GB" if "spazio_gb" in salute else "") + ".")
    text = "\n".join(lines)
    return text if len(text) <= MASSIMO else text[:MASSIMO] + "\n\n(troncato)"


def _numero(amb) -> int:
    for item in amb.gh.pages(f"/repos/{amb.privato}/issues?state=open"):
        if item.get("title") == TITOLO and "pull_request" not in item and SEGNO in (item.get("body") or ""):
            return item["number"]
    created = amb.gh.call("POST", f"/repos/{amb.privato}/issues",
                          {"title": TITOLO, "body": SEGNO + "\nIn preparazione."})
    return created["number"]


def _runner(amb) -> dict:
    out = {}
    for key, status in (("in_coda", "queued"), ("in_corso", "in_progress")):
        try:
            out[key] = amb.gh.call("GET", f"/repos/{amb.privato}/actions/runs?status={status}&per_page=1")["total_count"]
        except Exception:  # noqa: BLE001 - the panel must never stop a job
            out[key] = None
    return out


def aggiorna(amb, salute: Optional[dict] = None, origine: str = "") -> bool:
    """Rewrite the description of the issue. Returns True when it changed."""
    number = _numero(amb)
    body = componi(amb, panoramica.leggi(amb), salute or {}, _runner(amb), origine or "aggiornamento")
    current = amb.gh.call("GET", f"/repos/{amb.privato}/issues/{number}").get("body") or ""
    # The first two lines hold the time: a change only there is not a change.
    if current.split("\n", 2)[2:] == body.split("\n", 2)[2:]:
        return False
    amb.gh.call("PATCH", f"/repos/{amb.privato}/issues/{number}", {"body": body})
    return True
