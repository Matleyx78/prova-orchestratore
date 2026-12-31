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
    "{smistamento}"
    "{tempo}"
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
        "in «Ripresa dopo una decisione». Se sei l'esecutore e la catena ha uno «Smistamento di …», "
        "applica anche le sue [bloccante] e quelle del giro che si era fermato. {motivo}"
    ),
    "revisione": (
        "Sei il revisore della pull request #{pr} di {repo} (issue #{issue}). Rivedi la pull request "
        "come dice AGENTS.md in «Revisione (revisore)», giro {giro}: un solo commento «Revisione di "
        "{agente}» con «Giro di revisione: {giro}». Nell'esito conta le segnalazioni per classe. "
        "Non fare commit.{verbale}{anticipata}"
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
        "(revisore)». Non fare commit.{diretto}"
    ),
    "smistamento-arresto": (
        "Sei il revisore della issue #{issue} di {repo}. L'esecutore si è fermato su almeno una "
        "[decisione]: smista il suo ultimo commento di arresto, nella pull request se c'è, altrimenti "
        "nella issue, come dicono le istruzioni degli agenti in «Smistamento». {forma} Non fare commit: "
        "se non resta nessuna [decisione], l'esecutore lo fa ripartire la macchina."
    ),
    "smistamento-revisione": (
        "Sei l'esecutore della pull request #{pr} di {repo} (issue #{issue}). Smista le segnalazioni "
        "[decisione] della revisione, giro {giro}, come dicono le istruzioni degli agenti in "
        "«Smistamento». {forma} Se non resta nessuna [decisione], correggi subito, sullo stesso ramo, le "
        "[bloccante] nate dallo smistamento e quelle del giro {giro}, come in «Correzioni (esecutore)»; "
        "se ne resta una, non correggere niente."
    ),
    "correzioni-analisi": (
        "Sei l'esecutore della pull request #{pr} di {repo} (issue #{issue}). La CI del commit {sha} non "
        "passa dopo {massimo} correzioni. Il revisore l'ha analizzata ed è un caso diretto: applica il suo "
        "ultimo commento «Analisi di …», sullo stesso ramo, e pubblica. È l'ultimo tentativo."
    ),
}

FORMA_SMISTAMENTO = (
    "Un solo commento che comincia con «Smistamento di {agente}», senza scrivere «Giro di revisione:», "
    "con ogni punto su una riga che comincia con la sua classe: [bloccante] se una regola esistente lo "
    "decide (cita la regola, con l'esempio risolto); [decisione] se nessuna regola lo decide; "
    "[facoltativa] se non serve cambiare niente. Se resta almeno una [decisione]: «Fermarsi per una "
    "decisione», con l'etichetta `decisione` ed esito «decisione»; la riga da copiare porta il nome "
    "dell'esecutore, «{esecutore} Decisione del responsabile: …»."
)

TEMPO = (
    "- hai al massimo {minuti} minuti, compilazioni comprese: poi la macchina ferma la sessione. Fai commit "
    "locali a mano a mano, anche prima della pre-verifica: un tentativo nuovo riparte da lì;\n")

# Whether a [decisione] of this job goes first to the other agent.
SMISTAMENTO = {
    "attivo": (
        "- smistamento attivo: se ti fermi per almeno una [decisione] (un buco che nessuna regola "
        "esistente decide), **non** mettere l'etichetta `decisione`. Scrivi il commento con ogni punto su "
        "una riga che comincia con «[decisione]», togli AA-Presa in carico e termina con esito "
        "«decisione»: la controlla prima l'altro agente. Se ti fermi per un altro motivo (un caso di "
        "riferimento sbagliato, un buco del contratto, il giro 3) vale «Fermarsi per una decisione», con "
        "l'etichetta;\n"),
    "finito": (
        "- niente smistamento per questo lavoro: una [decisione] va diretta al responsabile, come in "
        "«Fermarsi per una decisione», con l'etichetta `decisione`;\n"),
}

DIRETTO = (
    " Se è un caso diretto (causa e correzione solo nei file del pacchetto, nessuna scheda, regola, "
    "contratto o caso di riferimento da cambiare, una strada sola) scrivi nel commento una riga che "
    "comincia con «Caso diretto:» e il motivo, senza l'etichetta `decisione`: l'esecutore applica "
    "l'analisi. Altrimenti non scrivere quella riga."
)


# A review sent while the CI of the commit was still running (revisione_subito).
ANTICIPATA = (
    " La CI di questo commit è ancora in corso: non aspettarla, non guardarne l'esito e non "
    "segnalarla. La guarda la macchina, che mette `pronta` solo con la CI verde."
)

# Header of the description → report that its merge asks for (scripts/unisci.py
# of Tecnigrafo and solid-space look for the words at the start of a line).
VERBALI = {
    "Revisione della correzione: da fare": "Verbale della revisione della correzione",
    "Revisione del contratto: da fare": "Verbale della revisione del contratto",
}


def prompt(ruolo: str, descrizione: str = "", smistamento: str = "", diretto: bool = False,
           anticipata: bool = False, scrive: bool = False, **campi) -> str:
    if ruolo == "smistamento":
        ruolo = "smistamento-revisione" if campi["giro"] else "smistamento-arresto"
        campi["forma"] = FORMA_SMISTAMENTO.format(**campi)
    elif ruolo == "correzioni-ci" and campi["giro"] > campi.get("massimo", 3):
        ruolo = "correzioni-analisi"
    campi["smistamento"] = SMISTAMENTO.get(smistamento, "")
    campi["tempo"] = TEMPO.format(**campi) if scrive and campi.get("minuti") else ""
    campi["diretto"] = DIRETTO if diretto else ""
    campi["anticipata"] = ANTICIPATA if anticipata else ""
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
    return f"{body}\n\n{marcatore}".rstrip()
