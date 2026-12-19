"""Fault points for the F2 tests (tecnigrafo#1174, fase F2).

A fault is switched on by writing its name in /etc/macchina/guasti (one per
line, root-owned) or in the CATENA_GUASTO environment variable. A point that
is switched on fires once per process. In normal use the file is empty.
"""

from __future__ import annotations

import os
import pathlib

FILE = pathlib.Path(os.environ.get("CATENA_FILE_GUASTI", "/etc/macchina/guasti"))

PUNTI = {
    # name: what happens
    "dopo-avviato": "esce subito dopo aver scritto il marcatore «avviato»",
    "dopo-agente": "esce dopo la sessione dell'agente, prima di confrontare con GitHub",
    "prima-transizione": "esce dopo aver mandato il lavoro successivo, prima del marcatore",
    "timeout-dopo-scrittura": "dopo aver scritto il marcatore finge un timeout dell'API",
    "quota-finta": "tratta la sessione come finita per quota",
    "credenziale-finta": "tratta la sessione come finita per credenziale scaduta",
    "disco-pieno": "si comporta come con meno spazio del minimo",
}


class Guasto(SystemExit):
    pass


def attivi() -> set[str]:
    names = set(filter(None, os.environ.get("CATENA_GUASTO", "").split(",")))
    try:
        names |= {l.strip() for l in FILE.read_text(encoding="utf-8").splitlines() if l.strip()}
    except OSError:
        pass
    return names & set(PUNTI)


_FIRED: set[str] = set()


def acceso(nome: str) -> bool:
    if nome in _FIRED or nome not in attivi():
        return False
    _FIRED.add(nome)
    return True


def punto(nome: str) -> None:
    """Exit here if the fault is on (simulates a crash at this point)."""
    if acceso(nome):
        raise Guasto(97)
