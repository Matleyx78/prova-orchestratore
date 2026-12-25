"""The single "green" criterion, used by hand-overs and merges (4.7).

Green means, for one commit SHA:
- every expected check is present (no checks is never green);
- for every check name only its latest attempt counts;
- every latest attempt is completed with success, neutral or skipped.

Checks that say nothing about the code (``controlli_ignorati``: in Tecnigrafo
the job "unisci", the merge command, red after a refusal) do not count at all.
"""

from __future__ import annotations

import dataclasses
from typing import Iterable

OK = {"success", "neutral", "skipped"}
# Conclusions that point at the infrastructure rather than at the code.
INFRA = {"cancelled", "timed_out", "startup_failure", "stale"}
INFRA_TEXT = (
    "lost communication with the server",
    "runner has received a shutdown signal",
    "the hosted runner",
    "the operation was canceled",
    "no space left on device",
    "connection reset",
    "could not resolve host",
    "502 bad gateway",
    "503 service unavailable",
    "internal server error",
)


@dataclasses.dataclass(frozen=True)
class Esito:
    stato: str  # "verde", "rossa", "in-corso", "mancante"
    sha: str
    rossi: tuple[str, ...] = ()
    mancanti: tuple[str, ...] = ()
    infrastruttura: bool = False
    run_ids: tuple[int, ...] = ()


def latest_per_name(runs: Iterable[dict]) -> dict[str, dict]:
    latest: dict[str, dict] = {}
    for run in runs:
        name = run.get("name") or ""
        prev = latest.get(name)
        if prev is None or (run.get("id") or 0) > (prev.get("id") or 0):
            latest[name] = run
    return latest


def _run_id(run: dict) -> int | None:
    # check runs created by Actions link their workflow job in details_url:
    # .../actions/runs/<run id>/job/<job id>
    url = run.get("details_url") or ""
    parts = url.split("/")
    if "runs" in parts:
        try:
            return int(parts[parts.index("runs") + 1])
        except (ValueError, IndexError):
            return None
    return None


def valuta(sha: str, check_runs: Iterable[dict], attesi: Iterable[str],
           annotazioni: Iterable[str] = (), ignorati: Iterable[str] = ()) -> Esito:
    skip = set(ignorati)
    latest = latest_per_name(r for r in check_runs if r.get("name") not in skip)
    expected = list(attesi)
    missing = tuple(n for n in expected if n not in latest)
    if not latest:
        return Esito("mancante", sha, mancanti=missing or ("(nessun controllo)",))
    pending = [r for r in latest.values() if r.get("status") != "completed"]
    if pending:
        return Esito("in-corso", sha, mancanti=missing)
    if missing:
        return Esito("mancante", sha, mancanti=missing)
    red = [r for r in latest.values() if r.get("conclusion") not in OK]
    if not red:
        return Esito("verde", sha)
    text = " ".join(annotazioni).lower()
    infra = all(r.get("conclusion") in INFRA for r in red) or any(t in text for t in INFRA_TEXT)
    runs = tuple(sorted({i for i in (_run_id(r) for r in red) if i}))
    return Esito("rossa", sha, rossi=tuple(sorted(r["name"] for r in red)),
                 infrastruttura=infra, run_ids=runs)
