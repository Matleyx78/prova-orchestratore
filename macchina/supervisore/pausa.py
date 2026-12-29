"""Pause of the machine, the owner's switch: ``supervisore pausa on|off|stato``.

In pause the sessions in progress end as usual, and every new job goes in the
queue with one comment «macchina in pausa» (lavoro.py), so the runner is free
again in a few seconds. «Salute» leaves the queue alone until ``off``. Made to
install a new version without killing a session: wait for ``stato`` to say
that no job is in progress.
"""

from __future__ import annotations

import datetime as dt
import pathlib
from typing import Callable

from .stato import Stato

USO = "uso: supervisore pausa on [motivo] | off | stato"


def runner_al_lavoro() -> int:
    """Jobs running on the runners of this VM, of any kind (lavoro, ci-finita).

    A job holds the lock of its chain only after its first reads, and two jobs
    of one chain hold one lock: the processes of the runners miss nothing.
    """
    quanti = 0
    for path in pathlib.Path("/proc").glob("[0-9]*/cmdline"):
        try:
            primo = path.read_bytes().split(b"\0", 1)[0]
        except OSError:
            continue
        quanti += primo.endswith(b"Runner.Worker")
    return quanti


def situazione(st: Stato, runner: Callable[[], int] = runner_al_lavoro) -> list[str]:
    pausa, presi, coda, job = st.pausa(), st.blocchi_presi(), st.in_attesa(), runner()
    salute = bool(st.blocchi_presi("salute"))
    if pausa:
        righe = [f"macchina IN PAUSA dal {pausa['da'][:16].replace('T', ' ')} UTC"
                 + (f" ({pausa['motivo']})" if pausa.get("motivo") else "")]
    else:
        righe = ["macchina non in pausa"]
    nomi = ", ".join(n.removeprefix("catena-") for n in presi)
    righe.append(f"lavori in corso: {len(presi)}" + (f" ({nomi})" if presi else ""))
    righe.append(f"job sui runner: {job}" + ("; «Salute» in corso" if salute else ""))
    righe.append(f"lavori in coda: {len(coda)}")
    if pausa:
        libera = not presi and not job and not salute
        righe.append("si può installare: " + ("sì" if libera else "no, aspetta la fine dei lavori in corso"))
    return righe


def comando(st: Stato, argomenti: list[str], ora: dt.datetime,
            runner: Callable[[], int] = runner_al_lavoro) -> tuple[int, list[str], bool]:
    """Exit code, lines to print, and whether the queue must start again now."""
    azione = argomenti[0] if argomenti else "stato"
    if azione == "on":
        if st.pausa():
            return 0, ["la macchina era già in pausa"] + situazione(st, runner), False
        st.metti_in_pausa(ora, " ".join(argomenti[1:]).strip())
        return 0, situazione(st, runner) + [
            "i lavori nuovi aspettano in coda; per ripartire: supervisore pausa off"], False
    if azione == "off":
        if not st.pausa():
            return 0, ["la macchina non era in pausa"], False
        st.togli_pausa()
        coda = len(st.in_attesa())
        return 0, [f"pausa tolta: {coda} lavori in coda" + (", li rimanda «Salute» adesso" if coda else "")], bool(coda)
    if azione == "stato":
        return 0, situazione(st, runner), False
    return 2, [USO], False
