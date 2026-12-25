"""A [decisione] goes first to the other agent (AGENTS.md, "Smistamento"), and
the direct case of the analysis of a red CI."""

from __future__ import annotations

import datetime as dt

from supervisore import catena, ci, lavoro, protocollo, salute, vetrina
from tests.test_supervisore import REPO, T0, Base

ARRESTO = "Mi fermo prima di scrivere codice.\n\n**[decisione]** Lista vuota: la scheda non lo dice."
DECISO = "Smistamento di {}\n\n### [bloccante] Lista vuota\n\nRegola 1 di docs/REGOLE.md."
APERTO = "Smistamento di {}\n\n- **[decisione]** Pari merito: nessuna regola lo decide."


class SmistamentoTest(Base):
    def _esegui(self, azione, ev=None) -> str:
        self.agente.azioni = [azione]
        return lavoro.esegui(self.amb, ev or lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))

    def _commenta(self, n: int, body: str, stato: str = "finito", etichetta: bool = False, sha: str = ""):
        def azione(let, lav):
            if body:
                self.gh.commento_di(REPO, n, body)
            if etichetta:
                self.gh.aggiungi_etichetta(REPO, 10, "decisione")
            if sha:
                self.gh.push(REPO, 20, sha)
            let.esito = {"stato": stato, "sha": sha or None}
        return azione

    def _ci(self, sha: str, esito: str = "success") -> None:
        self.gh.controlli(REPO, sha, *((n, "completed", esito if n == "test" else "success") for n in
                          self.amb.cfg["repository"][REPO]["controlli_attesi"]))
        ci.gestisci(self.amb, {"repo": REPO, "sha": sha, "pr": 20})

    def _marca(self, n: int, ruolo: str, giro: int, stato: str = "concluso", sha=None, **altro) -> None:
        campi = dict(id=protocollo.id_lavoro(10, ruolo, giro), agente="codex", pr=20 if n == 20 else None)
        self.gh.commento_di(REPO, n, protocollo.Marcatore(
            catena=f"{REPO}#10", ruolo=ruolo, giro=giro, esecutore="codex", sha=sha, stato=stato,
            **{**campi, **altro}).testo())

    def _revisione(self, giro: int, testo: str, stato: str = "finito") -> str:
        """A review of #20 by Claude for round ``giro``."""
        for k in range(1, giro):
            self.gh.commento_di(REPO, 20, f"Revisione di Claude\n\nGiro di revisione: {k}")
        return self._esegui(
            self._commenta(20, f"Revisione di Claude\n\nGiro di revisione: {giro}\n\n{testo}", stato),
            lavoro.evento(REPO, 10, 20, "revisione", giro, "claude", "a" * 40))

    def assertResponsabile(self, n: int) -> None:
        self.assertEqual(self.eventi(), [])
        self.assertIn("decisione", self.gh.etichette_di(REPO, 10))
        last = [c["body"] for c in self.gh.comments[(REPO, n)]][-1]
        self.assertIn("`codex Decisione del responsabile: …`", last)
        self.assertNotIn("@codex", last)
        self.assertEqual(self.marcatori(n)[-1].stato, "concluso")

    # A stop of the executor.

    def test_arresto_deciso_da_una_regola(self) -> None:
        self.assertIn("smistamento a claude", self._esegui(self._commenta(10, ARRESTO, "decisione")))
        self.assertIn("smistamento attivo", self.agente.lavori[-1].prompt)
        self.assertNotIn("decisione", self.gh.etichette_di(REPO, 10))
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"], ev["pr"]), ("smistamento", 0, "claude", None))

        self.assertIn("riparte codex", self._esegui(self._commenta(10, DECISO.format("Claude")), ev))
        prompt = self.agente.lavori[-1].prompt
        self.assertIn("«Smistamento di Claude»", prompt)
        self.assertIn("«Codex Decisione del responsabile: …»", prompt)
        self.assertEqual(self.agente.lavori[-1].scelta.impegno, "high")
        self.assertIn("già fatto", lavoro.esegui(self.amb, ev))
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["agente"]), ("esecuzione", "codex"))

        def realizza(let, lav):
            self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
            let.esito = {"stato": "finito", "sha": "a" * 40}
        self.assertIn("attesa CI", self._esegui(realizza, ev))
        self.assertIn("«Smistamento di Claude»", self.agente.lavori[-1].prompt)
        self.assertIn("niente smistamento", self.agente.lavori[-1].prompt)
        self._ci("a" * 40)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"]), ("revisione", 1))

    def test_arresto_senza_regola(self) -> None:
        self._esegui(self._commenta(10, ARRESTO, "decisione"))
        [ev] = self.eventi()
        # The agent wrote the report and forgot the label: the machine sets it.
        self.assertIn("decisione dopo", self._esegui(self._commenta(10, APERTO.format("Claude"), "decisione"), ev))
        self.assertResponsabile(10)

    def test_arresto_senza_regola_con_etichetta(self) -> None:
        self._esegui(self._commenta(10, ARRESTO, "decisione"))
        [ev] = self.eventi()
        self._esegui(self._commenta(10, APERTO.format("Claude"), "decisione", etichetta=True), ev)
        self.assertResponsabile(10)

    def test_secondo_arresto_al_responsabile(self) -> None:
        self._marca(10, "smistamento", 0, agente="claude")
        ev = lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex", id="10-esecuzione-dopo-smistamento")
        self.assertIn("già fatto", self._esegui(self._commenta(10, ARRESTO, "decisione"), ev))
        self.assertResponsabile(10)

    def test_riparte_e_non_serve_un_commit(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self._marca(20, "smistamento", 0, agente="claude")
        ev = lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex", id="10-esecuzione-dopo-smistamento")
        self.assertIn("attesa CI", self._esegui(self._commenta(20, "Niente da cambiare."), ev))

    def test_etichetta_va_diretta(self) -> None:
        self.assertIn(": decisione", self._esegui(self._commenta(10, ARRESTO, "decisione", etichetta=True)))
        self.assertEqual(self.eventi(), [])

    def test_arresto_senza_commento_e_incompleto(self) -> None:
        for body, login in (("", None), (ARRESTO, "estraneo")):
            with self.subTest(login=login):
                def azione(let, lav):
                    if body:
                        self.gh.commento_di(REPO, 10, body, login)
                    let.esito = {"stato": "decisione"}
                ev = lavoro.evento(REPO, 10, None, "ripresa", 0, "codex", id=f"10-ripresa-{login}")
                self.assertIn("escalation", self._esegui(azione, ev))
                self.assertEqual([e["ruolo"] for e in self.eventi()], ["ripresa"])

    def test_smistamento_senza_classi_e_incompleto(self) -> None:
        self._esegui(self._commenta(10, ARRESTO, "decisione"))
        [ev] = self.eventi()
        self.assertIn("escalation", self._esegui(
            self._commenta(10, "Smistamento di Claude\n\nPunto 1: resta [decisione]."), ev))
        self.assertEqual([e["ruolo"] for e in self.eventi()], ["smistamento"])

    def test_spento(self) -> None:
        self.amb.cfg["repository"][REPO]["smistamento"] = False
        self.assertIn("escalation", self._esegui(self._commenta(10, ARRESTO, "decisione")))
        self.assertNotIn("smistamento", self.agente.lavori[-1].prompt.lower())
        self.eventi()
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self.assertIn("decisione dalla revisione", self._revisione(1, "[decisione] x"))
        self.assertEqual(self.eventi(), [])

    # A review.

    def test_revisione_decisa_da_una_regola(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self.assertIn("smistamento a codex", self._revisione(1, "[decisione] x\n\n[bloccante] y", "decisione"))
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"], ev["pr"]), ("smistamento", 1, "codex", 20))
        self.gh.controlli(REPO, "b" * 40, ("test", "in_progress", None))
        self.assertIn("attesa CI", self._esegui(self._commenta(20, DECISO.format("Codex"), sha="b" * 40), ev))
        self.assertIn("quelle del giro 1", self.agente.lavori[-1].prompt)
        self.assertEqual(self.agente.lavori[-1].ramo, "ramo")
        self._ci("b" * 40)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"]), ("revisione", 2, "claude"))
        # The same point again: to the owner, without a second triage.
        self.assertIn("decisione dalla revisione", self._esegui(self._commenta(
            20, "Revisione di Claude\n\nGiro di revisione: 2\n\n[decisione] x"), ev))
        self.assertIn("niente smistamento", self.agente.lavori[-1].prompt)
        self.assertEqual(self.eventi(), [])

    def test_revisione_senza_commit_da_fare(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self._revisione(1, "[decisione] x")
        [ev] = self.eventi()
        self._esegui(self._commenta(20, "Smistamento di Codex\n\n[facoltativa] x: sotto soglia."), ev)
        self._ci("a" * 40)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"]), ("revisione", 2))

    def test_revisione_senza_regola(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self._revisione(2, "[decisione] x")
        [ev] = self.eventi()
        self.assertIn("decisione dopo", self._esegui(self._commenta(20, APERTO.format("Codex")), ev))
        self.assertIn("decisione", self.gh.etichette_di(REPO, 20))
        self.assertResponsabile(20)

    def test_giro_3_al_responsabile(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self.assertIn("decisione dalla revisione", self._revisione(3, "[decisione] x"))
        self.assertEqual(self.eventi(), [])

    def test_revisione_decisione_senza_segnalazioni(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self.assertIn("escalation", self._revisione(1, "[bloccante] x", "decisione"))
        self.assertNotIn("pronta", self.gh.etichette_di(REPO, 20))

    def test_uno_per_tipo(self) -> None:
        # A stop already sorted does not use up the one of the review, also
        # when it was in a correction merged since.
        self._marca(10, "smistamento", 0, agente="claude")
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self.assertIn("smistamento a codex", self._revisione(1, "[decisione] x"))
        fix = self.gh.nuova_pr(REPO, 15, 10, "f" * 40)
        fix.update(body="Avvia dopo il merge: #10", state="closed")
        self._marca(15, "smistamento", 1)
        ch = catena.leggi(self.gh, REPO, 10, "Matleyx78")
        self.assertEqual(catena.smistamenti_fatti(self.gh, ch, "Matleyx78"), {"arresto", "revisione"})

    def test_agente_sbagliato(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        for giro, pr, agente in ((0, None, "codex"), (1, 20, "claude"), (1, None, "codex")):
            with self.subTest(giro=giro, agente=agente), self.assertRaises(lavoro.Rifiuto):
                lavoro.esegui(self.amb, lavoro.evento(REPO, 10, pr, "smistamento", giro, agente))

    def test_salute_e_vetrina(self) -> None:
        self._marca(10, "smistamento", 0, "avviato", agente="claude")
        self.amb.ora = lambda: T0 + dt.timedelta(hours=6)
        salute.controlla(self.amb, cred=None)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["agente"]), ("smistamento", "claude"))
        self.assertLessEqual(set(protocollo.RUOLI), set(vetrina.NOMI_RUOLO))

    # The direct case of an analysis.

    def _analisi(self, testo: str) -> str:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        for k in (1, 2, 3):
            self._marca(20, "correzioni-ci", k)
        return self._esegui(self._commenta(20, "Analisi di Claude\n\n" + testo),
                            lavoro.evento(REPO, 10, 20, "analisi", 0, "claude", "a" * 40))

    def test_caso_diretto_un_tentativo(self) -> None:
        self.assertIn("caso diretto", self._analisi("**Perché è un caso diretto:** solo il codice."))
        self.assertNotIn("ferma", self.gh.etichette_di(REPO, 20))
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"]), ("correzioni-ci", 4, "codex"))
        self.gh.controlli(REPO, "b" * 40, ("test", "in_progress", None))
        self._esegui(self._commenta(20, "", sha="b" * 40), ev)
        self.assertIn("ultimo tentativo", self.agente.lavori[-1].prompt)
        self._ci("b" * 40, "failure")
        self.assertEqual(self.eventi(), [])
        self.assertIn("ferma", self.gh.etichette_di(REPO, 20))

    def test_analisi_non_diretta(self) -> None:
        for testo in ("Due strade possibili.", "Caso diretto: no, cambia la scheda.",
                      "Non è un caso diretto: cambia la scheda.", "**Caso diretto:** **No**"):
            with self.subTest(testo=testo):
                self.assertIsNone(catena.DIRETTO.search(testo))
        self.assertIn("analisi scritta", self._analisi("Due strade possibili."))
        self.assertEqual(self.eventi(), [])
        self.assertIn("ferma", self.gh.etichette_di(REPO, 20))

    def test_caso_diretto_spento(self) -> None:
        self.amb.cfg["repository"][REPO]["caso_diretto"] = False
        self.assertIn("analisi scritta", self._analisi("Caso diretto: solo il codice."))
        self.assertNotIn("caso diretto", self.agente.lavori[-1].prompt.lower())
