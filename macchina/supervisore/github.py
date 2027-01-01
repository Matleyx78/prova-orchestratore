"""Small GitHub REST client: pagination, conditional requests, counting.

Only the standard library. Every request is counted, so F1 can estimate the
requests per chain (tecnigrafo#1174, 4.10). GET requests are conditional: a
304 answer does not count against the rate limit.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.request
from typing import Any, Callable, Iterator, Optional

API = "https://api.github.com"
_NEXT = re.compile(r'<([^>]+)>;\s*rel="next"')


class ErroreGitHub(RuntimeError):
    def __init__(self, status: int, message: str, path: str):
        super().__init__(f"GitHub {status} su {path}: {message}")
        self.status = status
        self.path = path
        # The hourly limit answers 403 (or 429), and it ends by itself.
        self.limite = status in (403, 429) and "rate limit" in message.lower()


class GitHub:
    def __init__(self, token: str, api: str = API,
                 opener: Optional[Callable[[urllib.request.Request, float], Any]] = None,
                 timeout: float = 30.0):
        self._token = token
        self._api = api.rstrip("/")
        self._open = opener or (lambda req, t: urllib.request.urlopen(req, timeout=t))
        self._timeout = timeout
        self._etags: dict[str, tuple[str, Any]] = {}
        self.richieste = 0
        self.non_modificate = 0

    def _request(self, method: str, url: str, body: Any = None) -> tuple[Any, dict]:
        headers = {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "macchina-catena",
        }
        cached = self._etags.get(url) if method == "GET" else None
        if cached:
            headers["If-None-Match"] = cached[0]
        data = json.dumps(body).encode() if body is not None else None
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, method=method, data=data, headers=headers)
        self.richieste += 1
        try:
            resp = self._open(req, self._timeout)
            with resp:
                raw = resp.read()
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                payload = json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            if exc.code == 304 and cached:
                self.non_modificate += 1
                return cached[1], {}
            text = exc.read().decode("utf-8", "replace")[:500]
            raise ErroreGitHub(exc.code, text, url) from None
        etag = resp_headers.get("etag")
        if method == "GET" and etag:
            self._etags[url] = (etag, payload)
        return payload, resp_headers

    def call(self, method: str, path: str, body: Any = None) -> Any:
        url = path if path.startswith("http") else f"{self._api}{path}"
        return self._request(method, url, body)[0]

    def pages(self, path: str) -> Iterator[Any]:
        """Every item of a paginated list (all pages, tecnigrafo#1174 4.10)."""
        sep = "&" if "?" in path else "?"
        url = f"{self._api}{path}{sep}per_page=100" if "per_page=" not in path else f"{self._api}{path}"
        while url:
            payload, headers = self._request("GET", url)
            items = payload
            if isinstance(payload, dict):
                # Endpoints like check-runs wrap the list in an object.
                items = next((v for v in payload.values() if isinstance(v, list)), [])
            yield from items or []
            match = _NEXT.search(headers.get("link", ""))
            url = match.group(1) if match else None

    # Helpers used by the machine.

    def commenti(self, repo: str, numero: int) -> list[dict]:
        return list(self.pages(f"/repos/{repo}/issues/{numero}/comments"))

    def commenta(self, repo: str, numero: int, testo: str) -> dict:
        return self.call("POST", f"/repos/{repo}/issues/{numero}/comments", {"body": testo})

    def etichette(self, repo: str, numero: int) -> set[str]:
        return {l["name"] for l in self.call("GET", f"/repos/{repo}/issues/{numero}/labels")}

    def aggiungi_etichetta(self, repo: str, numero: int, nome: str) -> None:
        self.call("POST", f"/repos/{repo}/issues/{numero}/labels", {"labels": [nome]})

    def togli_etichetta(self, repo: str, numero: int, nome: str) -> None:
        try:
            self.call("DELETE", f"/repos/{repo}/issues/{numero}/labels/{urllib.request.quote(nome)}")
        except ErroreGitHub as exc:
            if exc.status != 404:
                raise

    def manda_evento(self, repo: str, tipo: str, dati: dict) -> None:
        """repository_dispatch: queue a job or a CI result on the private repo."""
        self.call("POST", f"/repos/{repo}/dispatches", {"event_type": tipo, "client_payload": dati})


# The limit of requests starts again every hour. After a session near the limit
# of its role lavoro.yml may stop the job first: the same as a crash.
MINUTI_LIMITE = 60


def con_ripetizioni(fn: Callable[[], Any], minuti: float,
                    ora: Callable[[], dt.datetime], dormi: Callable[[float], None] = time.sleep,
                    attesa: float = 60.0) -> Any:
    """Retry a read on 5xx, 429 or network errors for up to ``minuti`` minutes,
    or up to MINUTI_LIMITE when the hourly limit of requests is over.

    Never used for writes: a write that timed out may have happened, so the
    caller reconciles instead. The last error is raised when time is up.
    """
    inizio = ora()
    fine = inizio + dt.timedelta(minutes=minuti)
    while True:
        try:
            return fn()
        except ErroreGitHub as exc:
            if exc.limite:
                fine = max(fine, inizio + dt.timedelta(minutes=MINUTI_LIMITE))
            elif exc.status < 500 and exc.status != 429:
                raise
            errore: Exception = exc
        except OSError as exc:  # URLError, timeouts, connection reset
            errore = exc
        resta = (fine - ora()).total_seconds()
        if resta <= 0:
            raise errore
        print(f"GitHub non risponde ({errore}): riprovo fra {min(attesa, resta):.0f} s", file=sys.stderr)
        dormi(min(attesa, resta))
