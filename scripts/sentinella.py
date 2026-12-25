"""Label as `ferma` the chains that stopped without saying so.

An open issue or pull request is a stuck chain when:
- the chain has started (a "Presa in carico" comment or a mention of an agent);
- it has none of the labels that mean "waiting for the owner" or "finished"
  (pronta, decisione, ferma, proposta, avvia-da-chat), unless it has
  `decisione` and the last comment is the owner's decision that no agent picked up;
- an issue is not handled by an open pull request that closes it;
- nothing has moved for at least SOGLIA_MINUTI minutes (and at most 24 hours:
  older items predate the sentinel and are left alone).

With MOTORE_CATENA=locale (the machine of tecnigrafo#1174) the sentinel is
the safety net of the machine (4.10):
- a chain counts as started also from a machine marker, and the time limit
  depends on the last marker: a job "avviato" may work up to 180 minutes, one
  "attesa-ci" waits up to 120, one "in-coda" (quota) up to 24 hours;
- with RUNNER_TOKEN it reads the runners of the private repository: no runner
  online means an issue «Macchina ferma» written with the job token, so the
  owner gets a GitHub notification even with the house off (4.11).

Environment: GITHUB_TOKEN, GITHUB_REPOSITORY, SOGLIA_MINUTI (default 30),
DRY_RUN=1 to only print, MOTORE_CATENA, RUNNER_TOKEN, MACCHINA_REPO.
"""

import datetime as dt
import json
import os
import re
import sys
import urllib.request

API = "https://api.github.com"
REPO = os.environ["GITHUB_REPOSITORY"]
TOKEN = os.environ["GITHUB_TOKEN"]
SOGLIA = int(os.environ.get("SOGLIA_MINUTI", "30") or "30")
DRY_RUN = os.environ.get("DRY_RUN") == "1"
# avvia-da-chat: the owner has to start Codex from the chat (scripts/da-chat.sh).
STOP_LABELS = {"pronta", "decisione", "ferma", "proposta", "avvia-da-chat"}
STARTED = re.compile(r"Presa in carico|@claude|@codex|<!-- catena v1:", re.IGNORECASE)
MOTORE = os.environ.get("MOTORE_CATENA") or "github"
MARKER = re.compile(r"<!-- catena v1: [^>]*?stato=([a-z-]+)[^>]*-->")
# Minutes without movement before a chain counts as stuck, by last marker.
LIMITI_MACCHINA = {"avviato": 180, "attesa-ci": 120, "in-coda": 24 * 60}
FERMA_TITOLO = "Macchina ferma"
DECIDED = re.compile(r"^\s*@\w+ Decisione del responsabile:", re.IGNORECASE)
CLOSES = re.compile(r"(?:closes|fixes|resolves)\s+#(\d+)", re.IGNORECASE)
# A pull request that closes no issue: the package waits for its merge.
AVVIA = re.compile(r"^[ \t]*(?:[-*][ \t]+)?Avvia dopo il merge:[ \t]*#(\d+)[ \t\r]*$",
                   re.IGNORECASE | re.MULTILINE)


def call(method: str, path: str, body=None):
    req = urllib.request.Request(
        f"{API}{path}",
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read() or "null")


def main() -> int:
    now = dt.datetime.now(dt.timezone.utc)
    items = call("GET", f"/repos/{REPO}/issues?state=open&per_page=100")
    handled_by_pr = set()
    for it in items:
        if "pull_request" in it:
            body = it.get("body") or ""
            handled_by_pr.update(int(n) for n in CLOSES.findall(body) or AVVIA.findall(body))

    for it in items:
        number = it["number"]
        labels = {lab["name"] for lab in it["labels"]}
        is_pr = "pull_request" in it
        decision_pending = "decisione" in labels and not labels & (STOP_LABELS - {"decisione"})
        if labels & STOP_LABELS and not decision_pending:
            continue
        if not is_pr and not any(l.startswith("agente:") for l in labels):
            continue
        if not is_pr and number in handled_by_pr and not decision_pending:
            continue
        updated = dt.datetime.fromisoformat(it["updated_at"].replace("Z", "+00:00"))
        idle = (now - updated).total_seconds() / 60
        if idle < SOGLIA or idle > 24 * 60:
            continue
        comments = call("GET", f"/repos/{REPO}/issues/{number}/comments?per_page=100")
        if not any(STARTED.search(c.get("body") or "") for c in comments):
            continue
        if MOTORE == "locale":
            states = [m for c in comments for m in MARKER.findall(c.get("body") or "")]
            limit = LIMITI_MACCHINA.get(states[-1], SOGLIA) if states else SOGLIA
            if idle < limit:
                continue
        last = comments[-1] if comments else None
        human = [c for c in comments if not c["user"]["login"].endswith("[bot]")]
        if decision_pending:
            # Waiting for the owner is fine; an answered decision that nobody
            # picked up is not.
            # Bot replies (for example "usage limits") do not count.
            if not human or not DECIDED.search(human[-1].get("body") or ""):
                continue
        held = "AA-Presa in carico" in labels
        text = (
            ("**Decisione non ripresa** (sentinella): " if decision_pending else "**Catena ferma** (sentinella): ")
            + f"nessun movimento da {int(idle)} minuti"
            + (f"; ultimo commento di {last['user']['login']} alle {last['created_at'][11:16]} UTC" if last else "")
            + "."
            + ("\n\nL'etichetta `AA-Presa in carico` è rimasta: l'agente si è probabilmente interrotto"
               " (errore, tempo scaduto, quota). Toglila prima di riavviare." if held else "")
            + "\n\nPer riprendere: togli `ferma` e riavvia l'ultimo passaggio."
        )
        kind = "PR" if is_pr else "issue"
        print(f"{kind} #{number}: ferma da {int(idle)} min" + (" (AA rimasta)" if held else ""))
        if not DRY_RUN:
            call("POST", f"/repos/{REPO}/issues/{number}/labels", {"labels": ["ferma"]})
            call("POST", f"/repos/{REPO}/issues/{number}/comments", {"body": text})
    if MOTORE == "locale":
        controlla_runner()
    return 0


def controlla_runner() -> None:
    """No runner online on the private repository: open «Macchina ferma»."""
    token = os.environ.get("RUNNER_TOKEN", "")
    privato = os.environ.get("MACCHINA_REPO") or "Matleyx78/macchina-catena"
    if not token:
        print("RUNNER_TOKEN manca: stato della macchina non controllato")
        return
    req = urllib.request.Request(f"{API}/repos/{privato}/actions/runners?per_page=100",
                                 headers={"Authorization": f"Bearer {token}",
                                          "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            runners = json.loads(resp.read())["runners"]
    except Exception as exc:  # noqa: BLE001 - reported, never fatal
        print(f"runner non letti: {exc}")
        return
    online = [r for r in runners if r.get("status") == "online"
              and any(l.get("name") == "catena" for l in r.get("labels", []))]
    issues = call("GET", f"/repos/{REPO}/issues?state=open&per_page=100")
    open_alarm = [i for i in issues if i.get("title") == FERMA_TITOLO and "pull_request" not in i]
    names = ", ".join(r["name"] for r in online) or "nessuno"
    print(f"runner online: {names}")
    if DRY_RUN:
        return
    if not online and not open_alarm:
        call("POST", f"/repos/{REPO}/issues", {
            "title": FERMA_TITOLO,
            "body": ("Nessun runner della macchina è online sul repository privato "
                     f"`{privato}` (sentinella, tecnigrafo#1174 4.10).\n\n"
                     "Controlla la VM e il servizio del runner. Per tornare a GitHub: variabile "
                     "`MOTORE_CATENA` = `github`, dopo la riconciliazione (docs/MACCHINA.md)."),
        })
    elif online and open_alarm:
        for issue in open_alarm:
            call("POST", f"/repos/{REPO}/issues/{issue['number']}/comments",
                 {"body": f"La macchina è di nuovo online ({names})."})
            call("PATCH", f"/repos/{REPO}/issues/{issue['number']}", {"state": "closed"})


if __name__ == "__main__":
    sys.exit(main())
