"""Start an agent and read what it does (tecnigrafo#1174, 4.5 and 4.6).

The supervisor never runs the CLIs itself. It builds a job description, hands
it to the root wrapper ``bin/avvia-agente`` through sudo, and reads the event
stream that comes back on stdout:

    supervisore --sudo--> avvia-agente --systemd-run (uid agente-*, limits)--> dentro.py --> CLI

The first line on stdin is the agent's GitHub token, so it never shows up in a
command line or in a file. This module also reads the stream: model checks,
structured result, quota errors.
"""

from __future__ import annotations

import dataclasses
import json
import re
import subprocess
import time
from typing import Iterable, Optional

from . import configurazione

AVVIA = "/srv/macchina/bin/avvia-agente"

# Messages of the CLIs that mean "usage limit", not "the work failed" (4.10).
_QUOTA = re.compile(
    r"usage limit|rate[ _-]?limit|quota|limit (has been )?reached|too many requests"
    r"|you've hit your|resets? (at|in)|try again (at|in)|\b429\b",
    re.IGNORECASE,
)
_RESET = re.compile(r"(?:try again|resets?) (?:at|in) ([^.\n]+)", re.IGNORECASE)
_AUTH = re.compile(r"not logged in|unauthori[sz]ed|\b401\b|invalid (api key|token|credentials)"
                   r"|token (has )?expired|please (log ?in|run .*login)", re.IGNORECASE)

# Credentials an agent might print (its environment, a config file): GitHub
# tokens, Anthropic and OpenAI keys, JWTs. The session logs are readable by the
# group osservatori, so they never hold one (best effort: the exact token of
# the job is also masked by value).
_SEGRETI = re.compile(
    r"github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}"
    r"|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")
OSCURATO = "[segreto oscurato]"


def oscura(testo: str, segreti: Iterable[str] = ()) -> str:
    """Mask credentials in a line before it goes to a session log."""
    for valore in segreti:
        if len(valore) >= 8:
            testo = testo.replace(valore, OSCURATO)
    return _SEGRETI.sub(OSCURATO, testo)


@dataclasses.dataclass
class Lavoro:
    """What the wrapper needs to start one agent session."""

    agente: str
    repo: str
    clone: str
    ramo: Optional[str]  # branch to check out; None = the default branch
    ramo_principale: str
    prompt: str
    scelta: configurazione.Scelta
    sessione: str  # UUID for Claude; for Codex the machine reads thread_id back
    minuti: int
    cpu: str
    memoria: str
    ripresa: Optional[str] = None  # session/thread id to resume
    riprendi: bool = False  # keep what an interrupted run of this job left in the clone

    def descrizione(self) -> dict:
        return {
            "agente": self.agente,
            "repo": self.repo,
            "clone": self.clone,
            "ramo": self.ramo,
            "ramo_principale": self.ramo_principale,
            "prompt": self.prompt,
            "modello": self.scelta.modello,
            "impegno": self.scelta.impegno,
            "sessione": self.sessione,
            "ripresa": self.ripresa,
            "riprendi": self.riprendi,
        }


@dataclasses.dataclass
class Lettura:
    """What the machine learned from one agent session."""

    agente: str
    richiesto: configurazione.Scelta
    versione_cli: str = ""
    modello_init: str = ""
    permessi: str = ""
    modelli_visti: set = dataclasses.field(default_factory=set)
    impegni_registro: set = dataclasses.field(default_factory=set)
    modelli_registro: set = dataclasses.field(default_factory=set)
    registro_letto: bool = False
    sessione: str = ""
    esito: Optional[dict] = None
    errori: list = dataclasses.field(default_factory=list)
    quota: bool = False
    riavvio_quota: str = ""
    credenziale: bool = False
    uscita: Optional[int] = None
    scaduto: bool = False  # stopped at the time limit of its role
    token_ingresso: int = 0
    token_uscita: int = 0
    eventi: int = 0
    memoria_mb: Optional[int] = None  # peak of the job, page cache included
    uccisi_memoria: Optional[int] = None  # processes killed by the kernel

    # Model and effort really used, read from the session (P3).

    def modello_ok(self) -> Optional[bool]:
        """True/False when the model could be read, None when it could not."""
        seen = (set(self.modelli_visti) | set(self.modelli_registro)) - {"<synthetic>"}
        if self.modello_init:
            seen.add(self.modello_init)
        if not seen:
            return None
        want = self.richiesto.modello
        return all(m == want or m.startswith(want + "-") for m in seen)

    def impegno_ok(self) -> Optional[bool]:
        if not self.impegni_registro:
            return None
        return self.impegni_registro == {self.richiesto.impegno}

    def riga_modello(self) -> str:
        models = sorted(set(self.modelli_visti) | set(self.modelli_registro) | ({self.modello_init} - {""}))
        efforts = sorted(self.impegni_registro)
        source = "dal registro della sessione" if self.registro_letto else "registro non letto"
        return (f"Avviato dalla macchina: {self.versione_cli or self.agente}, "
                f"{', '.join(models) or 'modello non letto'}, "
                f"impegno {', '.join(efforts) or 'non letto'} ({source}; "
                f"richiesti {self.richiesto.modello} e {self.richiesto.impegno}, {self.richiesto.origine})")

    # Stream reading.

    def leggi_righe(self, righe: Iterable[str]) -> "Lettura":
        for line in righe:
            self.leggi_riga(line)
        return self

    def leggi_riga(self, line: str) -> None:
        line = line.strip()
        if not line:
            return
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            self._testo(line)
            return
        if not isinstance(ev, dict):
            return
        self.eventi += 1
        kind = ev.get("type", "")
        if kind.startswith("macchina."):
            self._macchina(ev)
        elif self.agente == "claude":
            self._claude(ev)
        else:
            self._codex(ev)

    def _testo(self, text: str) -> None:
        if _QUOTA.search(text):
            self.quota = True
            match = _RESET.search(text)
            if match:
                self.riavvio_quota = match.group(1).strip()
        if _AUTH.search(text):
            self.credenziale = True

    def _macchina(self, ev: dict) -> None:
        kind = ev["type"]
        if kind == "macchina.versione":
            self.versione_cli = ev.get("versione", "")
        elif kind == "macchina.registro":
            self.registro_letto = bool(ev.get("letto"))
            self.modelli_registro.update(m for m in ev.get("modelli", []) if m)
            self.impegni_registro.update(e for e in ev.get("impegni", []) if e)
            if ev.get("sessione"):
                self.sessione = ev["sessione"]
        elif kind == "macchina.risorse":
            self.memoria_mb = ev.get("memoria_mb")
            self.uccisi_memoria = ev.get("uccisi_memoria")
        elif kind == "macchina.uscita":
            self.uscita = ev.get("codice")
        elif kind == "macchina.errore":
            self.errori.append(ev.get("messaggio", ""))
            self._testo(ev.get("messaggio", ""))

    def _claude(self, ev: dict) -> None:
        kind = ev.get("type")
        if kind == "system" and ev.get("subtype") == "init":
            self.modello_init = ev.get("model", "")
            self.permessi = ev.get("permissionMode", "")
            self.sessione = ev.get("session_id", self.sessione)
        elif kind == "assistant":
            model = (ev.get("message") or {}).get("model")
            if model and model != "<synthetic>":
                self.modelli_visti.add(model)
        elif kind == "result":
            usage = ev.get("usage") or {}
            self.token_ingresso += int(usage.get("input_tokens") or 0)
            self.token_uscita += int(usage.get("output_tokens") or 0)
            if ev.get("is_error"):
                msg = str(ev.get("result") or ev.get("terminal_reason") or "errore")
                self.errori.append(msg)
                self._testo(msg)
            out = ev.get("structured_output")
            if out is None:
                out = _json_o_niente(ev.get("result"))
            if isinstance(out, dict):
                self.esito = out

    def _codex(self, ev: dict) -> None:
        kind = ev.get("type")
        if kind == "thread.started":
            self.sessione = ev.get("thread_id", self.sessione)
        elif kind == "item.completed":
            item = ev.get("item") or {}
            if item.get("type") == "agent_message":
                out = _json_o_niente(item.get("text"))
                if isinstance(out, dict):
                    self.esito = out
        elif kind == "turn.completed":
            usage = ev.get("usage") or {}
            self.token_ingresso += int(usage.get("input_tokens") or 0)
            self.token_uscita += int(usage.get("output_tokens") or 0)
        elif kind in ("turn.failed", "error"):
            err = ev.get("error") or {}
            msg = err.get("message") if isinstance(err, dict) else None
            msg = msg or ev.get("message") or json.dumps(ev)[:300]
            self.errori.append(msg)
            self._testo(msg)


def _json_o_niente(text) -> Optional[dict]:
    if not isinstance(text, str):
        return None
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):] if "{" in text else text
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start < 0 or end <= start:
            return None
        try:
            value = json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            return None
    return value if isinstance(value, dict) else None


def avvia(lavoro: Lavoro, token_github: str, registro=None, comando: str = AVVIA,
          prefisso: tuple = ("sudo", "-n")) -> Lettura:
    """Run one session through the wrapper and read its stream."""
    lettura = Lettura(agente=lavoro.agente, richiesto=lavoro.scelta)
    args = [*prefisso, comando, lavoro.agente, lavoro.cpu, lavoro.memoria, str(lavoro.minuti * 60)]
    inizio = time.monotonic()
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, bufsize=1) as proc:
        assert proc.stdin and proc.stdout
        proc.stdin.write(token_github + "\n")
        proc.stdin.write(json.dumps(lavoro.descrizione()) + "\n")
        proc.stdin.close()
        for line in proc.stdout:
            if registro is not None:
                registro.write(oscura(line, (token_github,)))
            lettura.leggi_riga(line)
        proc.wait()
    if lettura.uscita is None:
        # dentro.py did not reach its end: systemd stopped it (RuntimeMaxSec),
        # or it died. At the limit it takes the session log with it, so the
        # effort cannot be read: that is not a wrong model.
        lettura.uscita = proc.returncode
        lettura.scaduto = time.monotonic() - inizio >= lavoro.minuti * 60
    return lettura
