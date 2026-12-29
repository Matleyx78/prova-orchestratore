"""Local state of the machine: locks, quota, blocked credentials, waiting jobs.

GitHub is the source of truth for the chains (P1). This directory only keeps
what GitHub cannot hold: which agent is suspended for quota and until when,
which credential is blocked, and the jobs to send again when they come back.
Losing it costs at most a resend, never a duplicate (jobs are idempotent).
"""

from __future__ import annotations

import contextlib
import datetime as dt
import fcntl
import json
import os
import pathlib
import re
import time
from typing import Iterator, Optional


class Stato:
    def __init__(self, cartella: pathlib.Path, blocchi: pathlib.Path):
        self.cartella = cartella
        self.blocchi = blocchi

    def _file(self, name: str) -> pathlib.Path:
        self.cartella.mkdir(parents=True, exist_ok=True)
        return self.cartella / name

    def _read(self, name: str, default):
        try:
            return json.loads(self._file(name).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return default

    def _write(self, name: str, data) -> None:
        path = self._file(name)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, path)

    # Locks: one job per chain, a few Codex sessions at a time (R7,
    # limiti.codex_sessioni). GitHub's concurrency groups keep only one pending
    # job and cancel the others, so the queue is the runner's and the exclusion
    # is a file lock here.

    @contextlib.contextmanager
    def blocco(self, nome: str, attendi: bool = True) -> Iterator[bool]:
        self.blocchi.mkdir(parents=True, exist_ok=True)
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", nome)
        with open(self.blocchi / f"{safe}.lock", "w") as fh:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | (0 if attendi else fcntl.LOCK_NB))
            except BlockingIOError:
                yield False
                return
            try:
                yield True
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN)

    @contextlib.contextmanager
    def blocco_entro(self, nome: str, secondi: float, pausa: float = 1.0) -> Iterator[bool]:
        """Like `blocco`, but waits `secondi` at most: False when still taken."""
        fine = time.monotonic() + secondi
        while True:
            with self.blocco(nome, attendi=False) as libero:
                if libero or time.monotonic() >= fine:
                    yield libero
                    return
            time.sleep(min(pausa, max(0.0, fine - time.monotonic())))

    @contextlib.contextmanager
    def posto(self, nome: str, posti: int, pausa: float = 5.0) -> Iterator[int]:
        """One of `posti` places with this name; waits until one is free.

        The first place is the lock `nome` itself, so with one place this is
        `blocco(nome)` and a job started by an older version still counts.
        """
        nomi = [nome] + [f"{nome}-{n}" for n in range(2, max(1, int(posti)) + 1)]
        while True:
            for numero, uno in enumerate(nomi, start=1):
                with self.blocco(uno, attendi=False) as libero:
                    if libero:
                        yield numero
                        return
            time.sleep(pausa)

    # Quota (4.10): no reserve; at the first limit error the agent is
    # suspended until the reset, or for one hour when the reset is unknown.

    def sospendi(self, agente: str, fino: dt.datetime, motivo: str) -> None:
        data = self._read("quota.json", {})
        data[agente] = {"fino": fino.isoformat(), "motivo": motivo}
        self._write("quota.json", data)

    def sospeso_fino(self, agente: str, ora: dt.datetime) -> Optional[dt.datetime]:
        entry = self._read("quota.json", {}).get(agente)
        if not entry:
            return None
        until = dt.datetime.fromisoformat(entry["fino"])
        return until if until > ora else None

    def quota(self) -> dict:
        return self._read("quota.json", {})

    # Credentials (4.9): a failed renewal blocks the agent until a new login.

    def blocca_credenziale(self, agente: str, motivo: str, ora: dt.datetime) -> None:
        data = self._read("credenziali.json", {})
        data[agente] = {"da": ora.isoformat(), "motivo": motivo}
        self._write("credenziali.json", data)

    def sblocca_credenziale(self, agente: str) -> None:
        data = self._read("credenziali.json", {})
        data.pop(agente, None)
        self._write("credenziali.json", data)

    def credenziale_bloccata(self, agente: str) -> Optional[dict]:
        return self._read("credenziali.json", {}).get(agente)

    # Pause (the owner's switch, `supervisore pausa`): the sessions in
    # progress end, every new job waits in the queue below.

    def metti_in_pausa(self, ora: dt.datetime, motivo: str = "") -> None:
        self._write("pausa.json", {"da": ora.isoformat(timespec="seconds"), "motivo": motivo})

    def togli_pausa(self) -> None:
        self._file("pausa.json").unlink(missing_ok=True)

    def pausa(self) -> Optional[dict]:
        data = self._read("pausa.json", None)
        return data if isinstance(data, dict) else None

    def blocchi_presi(self, prefisso: str = "catena-") -> list[str]:
        """Names of the locks held now: one per chain a job is working on."""
        presi = []
        for path in sorted(self.blocchi.glob(f"{prefisso}*.lock")):
            with open(path) as fh:
                try:
                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    presi.append(path.stem)
                else:
                    fcntl.flock(fh, fcntl.LOCK_UN)
        return presi

    # Jobs to send again (pause, quota, credential, disk, submodule pointer).

    # The queue is read and rewritten by the jobs of every runner and by the
    # salute timer at the same time: one lock, or a job written in between is
    # lost.
    def metti_in_attesa(self, evento: dict, motivo: str) -> None:
        with self.blocco("in-attesa"):
            data = self._read("in-attesa.json", [])
            key = json.dumps(evento, sort_keys=True)
            if all(json.dumps(e["evento"], sort_keys=True) != key for e in data):
                data.append({"evento": evento, "motivo": motivo})
            self._write("in-attesa.json", data)

    def prendi_in_attesa(self, pronto) -> list[dict]:
        """Remove and return the waiting jobs for which ``pronto(evento)`` is true."""
        with self.blocco("in-attesa"):
            data = self._read("in-attesa.json", [])
            take, keep = [], []
            for e in data:  # asked once per job: two answers could lose it or double it
                if pronto(e["evento"]):
                    take.append(e["evento"])
                else:
                    keep.append(e)
            self._write("in-attesa.json", keep)
        return take

    def in_attesa(self) -> list[dict]:
        return self._read("in-attesa.json", [])


def ora_di_ripristino(testo: str, ora: dt.datetime) -> dt.datetime:
    """Best-effort reset time from a quota message; one hour when unknown."""
    text = testo or ""
    m = re.search(r"(\d{1,2}):(\d{2})\s*(am|pm)?", text, re.IGNORECASE)
    if m:
        hour, minute = int(m.group(1)), int(m.group(2))
        if m.group(3) and m.group(3).lower() == "pm" and hour < 12:
            hour += 12
        if m.group(3) and m.group(3).lower() == "am" and hour == 12:
            hour = 0
        if hour < 24 and minute < 60:
            cand = ora.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if cand <= ora:
                cand += dt.timedelta(days=1)
            return cand
    m = re.search(r"(\d+)\s*(minute|min|hour|hr|h\b|day)", text, re.IGNORECASE)
    if m:
        n = int(m.group(1))
        unit = m.group(2).lower()
        delta = (dt.timedelta(minutes=n) if unit.startswith("min") else
                 dt.timedelta(days=n) if unit.startswith("day") else dt.timedelta(hours=n))
        return ora + delta + dt.timedelta(minutes=5)
    return ora + dt.timedelta(hours=1)
