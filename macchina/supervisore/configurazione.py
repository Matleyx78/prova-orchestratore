"""Configuration: macchina.toml, modelli.toml and the local overrides."""

from __future__ import annotations

import dataclasses
import pathlib
import re
import tomllib
from typing import Any, Optional

CODICE = pathlib.Path(__file__).resolve().parent.parent
LOCALE = pathlib.Path("/etc/macchina/macchina.toml")

_EFFORT_ORDER = ["low", "medium", "high", "xhigh", "max"]


# The effort that the plan gives to an issue (Tecnigrafo, scripts/apri-tappa.sh).
IMPEGNO = re.compile(r"\*\*Impegno:\*\*[ \t]*(molto alto|massimo|basso|medio|alto)\b", re.IGNORECASE)


class ErroreConfigurazione(ValueError):
    pass


def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out


def carica(base: Optional[pathlib.Path] = None, locale: Optional[pathlib.Path] = None) -> dict:
    base = base or CODICE / "macchina.toml"
    data = tomllib.loads(base.read_text(encoding="utf-8"))
    locale = LOCALE if locale is None else locale
    if locale.exists():
        data = _merge(data, tomllib.loads(locale.read_text(encoding="utf-8")))
    if data.get("versione") != 1:
        raise ErroreConfigurazione("macchina.toml: versione sconosciuta")
    return data


@dataclasses.dataclass(frozen=True)
class Scelta:
    modello: str
    impegno: str
    origine: str  # where the choice comes from, written in the transition


class Modelli:
    """Translate a band or a role into a full model id and an effort (R2)."""

    def __init__(self, data: dict[str, Any]):
        if data.get("versione") != 1:
            raise ErroreConfigurazione("modelli.toml: versione sconosciuta")
        self._data = data

    @classmethod
    def da_file(cls, path: Optional[pathlib.Path] = None) -> "Modelli":
        path = path or CODICE / "modelli.toml"
        return cls(tomllib.loads(path.read_text(encoding="utf-8")))

    def fascia_da_etichette(self, etichette: set[str]) -> Optional[str]:
        for label, band in self._data.get("etichette", {}).items():
            if label in etichette:
                return band
        return None

    def fascia_della_issue(self, etichette: set[str], testo: str) -> Optional[str]:
        """The band of an issue: the effort the plan wrote in it, when there is
        one, otherwise the difficulty label. The effort only chooses the band:
        what a band means for each agent stays in modelli.toml."""
        m = IMPEGNO.search(testo or "")
        band = self._data.get("impegni", {}).get(m.group(1).lower()) if m else None
        return band or self.fascia_da_etichette(etichette)

    def scegli(self, agente: str, ruolo: str, fascia: Optional[str],
               richiesta: Optional[Scelta] = None) -> Scelta:
        """The model and effort for a job.

        Reviews, references, analyses, resumptions and corrections use the
        role table; executions use the band of the issue. An explicit request
        of the owner ([impegno: …]) wins over the table and is recorded.
        """
        agent = self._data.get(agente)
        if not agent:
            raise ErroreConfigurazione(f"agente sconosciuto: {agente}")
        role_key = {"correzioni-ci": "correzioni"}.get(ruolo, ruolo)
        if role_key in agent.get("ruoli", {}):
            row = agent["ruoli"][role_key]
            origin = f"ruolo {role_key}"
        else:
            if not fascia or fascia not in agent.get("fasce", {}):
                raise ErroreConfigurazione(f"fascia sconosciuta per {agente}: {fascia!r}")
            row = agent["fasce"][fascia]
            origin = f"fascia {fascia}"
        choice = Scelta(row["modello"], row["impegno"], origin)
        if richiesta is not None:
            choice = Scelta(richiesta.modello or choice.modello,
                            richiesta.impegno or choice.impegno,
                            f"richiesta del responsabile ({richiesta.origine})")
        self.controlla(agente, choice)
        return choice

    def controlla(self, agente: str, scelta: Scelta) -> None:
        allowed = self._data[agente].get("impegni_ammessi", [])
        if scelta.impegno not in allowed:
            raise ErroreConfigurazione(f"impegno non ammesso per {agente}: {scelta.impegno!r}")
        if not scelta.modello or scelta.modello in {"opus", "sonnet", "haiku", "default"}:
            # Aliases follow the newest model: only full ids (4.5).
            raise ErroreConfigurazione(f"modello non completo: {scelta.modello!r}")

    def un_gradino_sopra(self, agente: str, impegno: str) -> Optional[str]:
        """The next effort for an escalation (R5), or None at the maximum."""
        allowed = self._data[agente].get("impegni_ammessi", [])
        top = self._data[agente].get("massimo_escalation", allowed[-1] if allowed else impegno)
        order = [e for e in _EFFORT_ORDER if e in allowed]
        if impegno not in order or impegno == top:
            return None
        nxt = order[order.index(impegno) + 1] if order.index(impegno) + 1 < len(order) else None
        if nxt is None or _EFFORT_ORDER.index(nxt) > _EFFORT_ORDER.index(top):
            return None
        return nxt
