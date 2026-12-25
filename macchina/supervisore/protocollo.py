"""Chain protocol v1: the hidden marker written in every transition comment.

The format (tecnigrafo#1174, R1) is written and read only here, so the
machine, the sentinel and "Dopo il merge" share one parser:

    <!-- catena v1: id=<job id> catena=<repo>#<issue> pr=<n|-> ruolo=<role>
         giro=<n> agente=<agent> esecutore=<agent> sha=<sha|-> stato=<state>
         tentativo=<n> -->

(on one line). Only the machine writes markers. A marker in a comment written
by anyone else is ignored by the readers that check the author.
"""

from __future__ import annotations

import dataclasses
import re
from typing import Iterable, Optional

VERSIONE = "v1"
STATI = ("in-coda", "avviato", "attesa-ci", "concluso", "interrotto")
RUOLI = ("esecuzione", "revisione", "correzioni", "correzioni-ci", "analisi", "ripresa",
         "smistamento")
AGENTI = ("claude", "codex")

# Order used to decide whether a transition is new: a job never goes back.
_ORDINE = {"in-coda": 0, "avviato": 1, "attesa-ci": 2, "concluso": 3, "interrotto": 3}

_MARKER = re.compile(r"<!-- catena (v\d+): ([^>]*?) -->")
_FIELD = re.compile(r"([a-z]+)=(\S+)")
_ID = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
_CATENA = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+#\d+$")
_SHA = re.compile(r"^[0-9a-f]{7,40}$")


class ErroreProtocollo(ValueError):
    """A marker that does not follow the protocol."""


@dataclasses.dataclass(frozen=True)
class Marcatore:
    id: str
    catena: str  # "owner/repo#issue"
    ruolo: str
    giro: int
    agente: str
    esecutore: str
    stato: str
    tentativo: int = 1
    pr: Optional[int] = None
    sha: Optional[str] = None

    def __post_init__(self) -> None:
        if not _ID.match(self.id):
            raise ErroreProtocollo(f"id non valido: {self.id!r}")
        if not _CATENA.match(self.catena):
            raise ErroreProtocollo(f"catena non valida: {self.catena!r}")
        if self.ruolo not in RUOLI:
            raise ErroreProtocollo(f"ruolo sconosciuto: {self.ruolo!r}")
        if self.agente not in AGENTI or self.esecutore not in AGENTI:
            raise ErroreProtocollo(f"agente sconosciuto: {self.agente!r}/{self.esecutore!r}")
        if self.stato not in STATI:
            raise ErroreProtocollo(f"stato sconosciuto: {self.stato!r}")
        if self.giro < 0 or self.tentativo < 1:
            raise ErroreProtocollo("giro o tentativo fuori intervallo")
        if self.sha is not None and not _SHA.match(self.sha):
            raise ErroreProtocollo(f"sha non valido: {self.sha!r}")

    @property
    def repo(self) -> str:
        return self.catena.split("#", 1)[0]

    @property
    def issue(self) -> int:
        return int(self.catena.split("#", 1)[1])

    def con(self, **changes) -> "Marcatore":
        return dataclasses.replace(self, **changes)

    def testo(self) -> str:
        fields = [
            f"id={self.id}",
            f"catena={self.catena}",
            f"pr={self.pr if self.pr is not None else '-'}",
            f"ruolo={self.ruolo}",
            f"giro={self.giro}",
            f"agente={self.agente}",
            f"esecutore={self.esecutore}",
            f"sha={self.sha or '-'}",
            f"stato={self.stato}",
            f"tentativo={self.tentativo}",
        ]
        return f"<!-- catena {VERSIONE}: {' '.join(fields)} -->"


def leggi(testo: str) -> list[Marcatore]:
    """Return the v1 markers found in a comment body, in order.

    Markers of an unknown version are skipped; a v1 marker with a bad field
    raises ErroreProtocollo, because only the machine writes them.
    """
    found = []
    for version, body in _MARKER.findall(testo or ""):
        if version != VERSIONE:
            continue
        values = dict(_FIELD.findall(body))
        try:
            found.append(Marcatore(
                id=values["id"],
                catena=values["catena"],
                pr=None if values.get("pr", "-") == "-" else int(values["pr"]),
                ruolo=values["ruolo"],
                giro=int(values["giro"]),
                agente=values["agente"],
                esecutore=values["esecutore"],
                sha=None if values.get("sha", "-") == "-" else values["sha"],
                stato=values["stato"],
                tentativo=int(values.get("tentativo", "1")),
            ))
        except (KeyError, ValueError) as exc:
            raise ErroreProtocollo(f"marcatore incompleto: {body!r}") from exc
    return found


def dai_commenti(commenti: Iterable[dict], autore: Optional[str] = None) -> list[Marcatore]:
    """Markers of a list of GitHub comments, oldest first.

    With ``autore``, only comments by that login count. Comments by the owner's
    account are where the machine writes, so callers also check the marker
    itself (a v1 marker that does not parse raises).
    """
    out = []
    for c in commenti:
        if autore is not None and (c.get("user") or {}).get("login") != autore:
            continue
        out.extend(leggi(c.get("body") or ""))
    return out


def ultimo(marcatori: Iterable[Marcatore], id: Optional[str] = None) -> Optional[Marcatore]:
    """The last marker, optionally of one job id."""
    last = None
    for m in marcatori:
        if id is None or m.id == id:
            last = m
    return last


def e_nuovo(precedente: Optional[Marcatore], nuovo: Marcatore) -> bool:
    """True when writing ``nuovo`` is a real transition for its job.

    Repeating a transition already written is not new, and a job never goes
    back to an earlier state within the same attempt.
    """
    if precedente is None or precedente.id != nuovo.id:
        return True
    if nuovo.tentativo != precedente.tentativo:
        return nuovo.tentativo > precedente.tentativo
    return _ORDINE[nuovo.stato] > _ORDINE[precedente.stato]


def id_lavoro(issue: int, ruolo: str, giro: int) -> str:
    """Deterministic job id: the same request twice gives the same id."""
    return f"{issue}-{ruolo}-g{giro}"
