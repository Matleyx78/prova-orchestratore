"""Restart a stopped chain from a comment `/riavvia` (tecnigrafo#1174).

The owner writes `/riavvia [motivo]` in the issue (or in its pull request),
also from the phone. This script, run by .github/workflows/riavvia.yml with
MOTORE_CATENA=locale, reads the last transition of the machine on that chain
and sends it again to the machine as a new attempt:

- last job "avviato", "in-coda" or "interrotto": the same job, new attempt;
- last job "attesa-ci": the CI is evaluated again;
- no transition yet: the execution, like scripts/avvia.sh;
- last job "concluso": nothing to restart, the reply says what to do;
- `decisione` on the issue: nothing, the reply asks for the decision.

It removes `ferma` from the issue and the pull request, and answers with a
comment that says what it sent.

Environment: GITHUB_TOKEN, GITHUB_REPOSITORY, NUMERO, BODY,
MACCHINA_DISPATCH_TOKEN, MACCHINA_REPO, DRY_RUN=1 to only print.
"""

from __future__ import annotations

import json
import os
import pathlib
import sys
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "macchina"))
from supervisore import catena, protocollo  # noqa: E402

API = "https://api.github.com"
OWNER = "Matleyx78"
CLOSES = catena.CLOSES


def call(method, path, token, body=None):
    req = urllib.request.Request(
        f"{API}{path}", method=method, data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        if method == "DELETE" and exc.code == 404:
            return None
        raise


def pages(path, token):
    out, page = [], 1
    while True:
        sep = "&" if "?" in path else "?"
        items = call("GET", f"{path}{sep}per_page=100&page={page}", token)
        out += items
        if len(items) < 100:
            return out
        page += 1


def scegli(repo: str, issue: int, pr: int | None, etichette: set, marcatori: list,
           motivo: str) -> tuple[str, dict | str]:
    """What to send: ("lavoro", event) / ("ci", event) / ("niente", reply)."""
    if "decisione" in etichette:
        return "niente", ("La catena aspetta una decisione: scrivi nella issue il commento "
                          "«Decisione del responsabile» con il nome dell'agente.")
    chain = f"{repo}#{issue}"
    last = protocollo.ultimo(m for m in marcatori if m.catena == chain)
    motivo = motivo or "riavvio con /riavvia"
    if last is None:
        agents = [l.split(":", 1)[1] for l in etichette if l.startswith("agente:")]
        if len(agents) != 1 or agents[0] not in protocollo.AGENTI:
            return "niente", "La issue non ha una sola etichetta `agente:`: non so chi avviare."
        return "lavoro", {"repo": repo, "issue": issue, "pr": pr, "ruolo": "esecuzione", "giro": 0,
                          "agente": agents[0], "sha": None, "motivo": motivo,
                          "opzioni": {"riavvio": 1}}
    if last.stato == "attesa-ci":
        return "ci", {"repo": repo, "sha": last.sha, "pr": last.pr, "evento": "riavvia",
                      "run_id": 0, "conclusione": "", "annotazioni": []}
    if last.stato == "concluso":
        return "niente", (f"L'ultimo lavoro della macchina su questa catena (`{last.id}`) è concluso: "
                          "non c'è niente da riavviare. Se la catena è ferma, guarda il commento "
                          "«Macchina» più recente per sapere a chi tocca.")
    return "lavoro", {"repo": repo, "issue": issue, "pr": last.pr, "ruolo": last.ruolo, "giro": last.giro,
                      "agente": last.agente, "sha": last.sha, "motivo": motivo,
                      "opzioni": {"id": last.id, "riavvio": 1}}


def main() -> int:
    repo = os.environ["GITHUB_REPOSITORY"]
    token = os.environ["GITHUB_TOKEN"]
    number = int(os.environ["NUMERO"])
    body = os.environ.get("BODY", "")
    motivo = body.split("\n", 1)[0][len("/riavvia"):].strip()
    dry = os.environ.get("DRY_RUN") == "1"

    item = call("GET", f"/repos/{repo}/issues/{number}", token)
    issue, pr = number, None
    if "pull_request" in item:
        found = catena.issue_della_pr(item)
        if len(found) > 1 or not CLOSES.search(item.get("body") or ""):
            # A correction of the specs: the chain that wrote it left a marker.
            chains = {m.catena for m in protocollo.dai_commenti(
                pages(f"/repos/{repo}/issues/{number}/comments", token), OWNER)}
            found = [n for n in found if f"{repo}#{n}" in chains]
        if not found:
            call("POST", f"/repos/{repo}/issues/{number}/comments", token,
                 {"body": "`/riavvia`: questa pull request non chiude nessuna issue (`Closes #N`) e "
                         "non è una correzione scritta da una catena della macchina."})
            return 0
        issue, pr = found[0], number
        item = call("GET", f"/repos/{repo}/issues/{issue}", token)
    else:
        for p in pages(f"/repos/{repo}/pulls?state=open", token):
            mine = any(int(n) == issue for n in CLOSES.findall(p.get("body") or ""))
            if not mine and catena.corregge(p, issue):
                mine = any(m.catena == f"{repo}#{issue}" for m in protocollo.dai_commenti(
                    pages(f"/repos/{repo}/issues/{p['number']}/comments", token), OWNER))
            if mine:
                pr = p["number"] if pr is None or p["number"] > pr else pr
    labels = {l["name"] for l in item.get("labels", [])}
    comments = pages(f"/repos/{repo}/issues/{issue}/comments", token)
    if pr:
        comments += pages(f"/repos/{repo}/issues/{pr}/comments", token)
        labels |= {l["name"] for l in call("GET", f"/repos/{repo}/issues/{pr}/labels", token)}
    comments.sort(key=lambda c: (c.get("created_at", ""), c.get("id", 0)))
    markers = protocollo.dai_commenti(comments, OWNER)

    kind, data = scegli(repo, issue, pr, labels, markers, motivo)
    print(kind, json.dumps(data, ensure_ascii=False))
    if dry:
        return 0
    if kind == "niente":
        call("POST", f"/repos/{repo}/issues/{number}/comments", token, {"body": data})
        return 0
    for n in {issue, pr} - {None}:
        call("DELETE", f"/repos/{repo}/issues/{n}/labels/ferma", token)
    target = os.environ.get("MACCHINA_REPO") or "Matleyx78/macchina-catena"
    dispatch = os.environ.get("MACCHINA_DISPATCH_TOKEN", "")
    if not dispatch:
        call("POST", f"/repos/{repo}/issues/{number}/comments", token,
             {"body": "`/riavvia`: manca il segreto `MACCHINA_DISPATCH_TOKEN`, niente mandato."})
        return 1
    call("POST", f"/repos/{target}/dispatches", dispatch,
         {"event_type": "lavoro" if kind == "lavoro" else "ci-finita", "client_payload": data})
    what = (f"{data['ruolo']} giro {data['giro']} ({data['agente']}), tentativo nuovo"
            if kind == "lavoro" else f"nuova valutazione della CI di `{(data['sha'] or '?')[:7]}`")
    call("POST", f"/repos/{repo}/issues/{number}/comments", token,
         {"body": f"`/riavvia`: tolta `ferma` e mandato alla macchina: {what}."})
    return 0


if __name__ == "__main__":
    sys.exit(main())
