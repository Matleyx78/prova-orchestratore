"""Tell the machine that a CI run finished (tecnigrafo#1174, 4.4 and 4.7).

Run by .github/workflows/ci-finita.yml with the job token, which can read the
check runs and their annotations: the machine gets the error lines without
anonymous reads from home. The machine computes the green criterion itself;
this event only wakes it up.

Environment: GITHUB_TOKEN (job), MACCHINA_DISPATCH_TOKEN (send to the private
repository), MACCHINA_REPO, GITHUB_REPOSITORY, SHA, RUN_ID, CONCLUSIONE, EVENTO,
PRS (JSON list of the workflow_run pull requests).
"""

import json
import os
import sys
import urllib.request

API = "https://api.github.com"
MAX_LINES = 20


def call(method, path, token, body=None):
    req = urllib.request.Request(
        path if path.startswith("http") else f"{API}{path}", method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                 "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
        return json.loads(raw) if raw else None


def main() -> int:
    repo = os.environ["GITHUB_REPOSITORY"]
    job_token = os.environ["GITHUB_TOKEN"]
    dispatch_token = os.environ.get("MACCHINA_DISPATCH_TOKEN", "")
    if not dispatch_token:
        print("MACCHINA_DISPATCH_TOKEN manca: niente da mandare")
        return 0
    sha = os.environ["SHA"]
    runs = call("GET", f"/repos/{repo}/commits/{sha}/check-runs?per_page=100", job_token)["check_runs"]
    lines = []
    for run in runs:
        if run.get("conclusion") in (None, "success", "neutral", "skipped"):
            continue
        try:
            notes = call("GET", f"/repos/{repo}/check-runs/{run['id']}/annotations?per_page=50", job_token)
        except Exception as exc:  # noqa: BLE001 - annotations are a help, not a must
            notes = []
            print(f"annotazioni di {run['name']} non lette: {exc}")
        for n in notes:
            lines.append(f"{run['name']}: {n.get('path', '')}:{n.get('start_line', '')} {n.get('message', '')}"[:300])
        if not notes:
            lines.append(f"{run['name']}: {run.get('conclusion')}")
    prs = json.loads(os.environ.get("PRS") or "[]")
    payload = {
        "repo": repo, "sha": sha, "pr": prs[0]["number"] if prs else None,
        "evento": os.environ.get("EVENTO", ""), "run_id": int(os.environ.get("RUN_ID") or 0),
        "conclusione": os.environ.get("CONCLUSIONE", ""), "annotazioni": lines[:MAX_LINES],
    }
    target = os.environ.get("MACCHINA_REPO") or "Matleyx78/macchina-catena"
    call("POST", f"/repos/{target}/dispatches", dispatch_token,
         {"event_type": "ci-finita", "client_payload": payload})
    print(json.dumps(payload, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
