"""Messages for the agents and for the transition comments (in Italian)."""

from __future__ import annotations

COMUNE = (
    "Sei stato avviato dalla macchina della catena (tecnigrafo#1174), non da un commento né "
    "dalla chat. Valgono AGENTS.md e la sezione «Avviato dalla macchina», con queste differenze "
    "rispetto a un avvio da GitHub:\n"
    "- non fare passaggi: non usare scripts/passa.sh né scrivere menzioni; il passaggio lo fa la macchina;\n"
    "- non aspettare la CI: non usare scripts/ci-attendi.sh; la CI la aspetta la macchina;\n"
    "- prima di ogni git push esegui la pre-verifica: `{preverifica}`; pubblica solo se passa, "
    "salvo che tocchi solo documenti o casi di riferimento;\n"
    "- presa in carico ed etichette come dice AGENTS.md (AA-Presa in carico all'inizio, tolta alla fine);\n"
    "- modello e impegno: la riga «Avviato dalla macchina» la scrive la macchina; tu scrivi "
    "«{modello}, impegno {impegno}» dove AGENTS.md chiede modello e impegno;\n"
    "- alla fine rispondi **solo** con l'esito strutturato richiesto (JSON), con lo SHA completo "
    "dell'ultimo commit pubblicato.\n"
)

COMPITI = {
    "esecuzione": (
        "Realizza la issue #{issue} di {repo}, o riprendila da dove si era fermata. Apri tu la pull "
        "request con gh pr create, con `Closes #{issue}`. Se serve una decisione, fermati come dice "
        "AGENTS.md («Fermarsi per una decisione») ed esito «decisione». {motivo}"
    ),
    "ripresa": (
        "Riprendi la issue #{issue} di {repo} dopo la decisione del responsabile, come dice AGENTS.md "
        "in «Ripresa dopo una decisione». {motivo}"
    ),
    "revisione": (
        "Sei il revisore della pull request #{pr} di {repo} (issue #{issue}). Rivedi la pull request "
        "come dice AGENTS.md in «Revisione (revisore)», giro {giro}: un solo commento «Revisione di "
        "{agente}» con «Giro di revisione: {giro}». Nell'esito conta le segnalazioni per classe. "
        "Non fare commit.{verbale}"
    ),
    "correzioni": (
        "Sei l'esecutore della pull request #{pr} di {repo} (issue #{issue}). Correggi le "
        "segnalazioni [bloccante] del giro di revisione {giro} (e della ripresa dopo la decisione, "
        "se c'è), come dice AGENTS.md in «Correzioni (esecutore)», sullo stesso ramo."
    ),
    "correzioni-ci": (
        "Sei l'esecutore della pull request #{pr} di {repo} (issue #{issue}). La CI del commit {sha} "
        "è rossa ({motivo}). Leggi gli errori, correggi sullo stesso ramo e pubblica. Tentativo "
        "{giro} di {massimo}."
    ),
    "analisi": (
        "La CI della pull request #{pr} di {repo} (issue #{issue}) non passa dopo {massimo} "
        "tentativi ({motivo}). Analizzala come dice AGENTS.md in «Analisi di una CI rossa "
        "(revisore)». Non fare commit."
    ),
}


# Header of the description → report that its merge asks for (scripts/unisci.py
# of Tecnigrafo and solid-space look for the words at the start of a line).
VERBALI = {
    "Revisione della correzione: da fare": "Verbale della revisione della correzione",
    "Revisione del contratto: da fare": "Verbale della revisione del contratto",
}


def prompt(ruolo: str, descrizione: str = "", **campi) -> str:
    campi["verbale"] = "".join(
        f" La descrizione dice «{testa}»: nello stesso commento scrivi anche, su una riga a sé che "
        f"comincia proprio così, senza #, «{verbale}»."
        for testa, verbale in VERBALI.items() if testa in descrizione)
    campi.setdefault("motivo", "")
    campi.setdefault("massimo", 3)
    return COMPITI[ruolo].format(**campi) + "\n\n" + COMUNE.format(**campi)


def commento(titolo: str, righe: list[str], marcatore: str) -> str:
    body = f"**Macchina**: {titolo}"
    if righe:
        body += "\n\n" + "\n".join(f"- {r}" for r in righe)
    return body + "\n\n" + marcatore
