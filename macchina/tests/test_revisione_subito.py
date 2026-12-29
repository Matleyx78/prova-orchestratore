"""The review that does not wait for the CI (``revisione_subito``, ci.py)."""

from __future__ import annotations

import datetime as dt
import threading
import time

from supervisore import ci, lavoro, salute, testi
from tests.test_supervisore import REPO, Base

A, B, C = "a" * 40, "b" * 40, "c" * 40


class RevisioneSubitoTest(Base):
    def setUp(self) -> None:
        super().setUp()
        rcfg = dict(self.amb.cfg["repository"][REPO], revisione_subito=True)
        self.amb.cfg["repository"] = dict(self.amb.cfg["repository"], **{REPO: rcfg})

    def _controlli(self, sha: str, stato: str = "completed", esito: str | None = "success") -> None:
        nomi = self.amb.cfg["repository"][REPO]["controlli_attesi"]
        self.gh.controlli(REPO, sha, *((n, stato if n == "test" else "completed",
                                        esito if n == "test" else "success") for n in nomi))

    def _esegue(self, let, lav) -> None:
        self.gh.nuova_pr(REPO, 20, 10, A)
        let.esito = {"stato": "finito", "pr": 20, "sha": A}

    def _rivede(self, giro: int, bloccanti: int = 0):
        def azione(let, lav):
            self.gh.commento_di(REPO, 20, f"Revisione di Claude\n\nGiro di revisione: {giro}\n\n"
                                + "\n".join(["[bloccante] x"] * bloccanti))
            let.esito = {"stato": "finito", "bloccanti": bloccanti}
        return azione

    def _pubblica(self, sha: str):
        def azione(let, lav):
            self.gh.push(REPO, 20, sha)
            let.esito = {"stato": "finito", "pr": 20, "sha": sha}
        return azione

    def _fino_alla_revisione(self) -> dict:
        """The execution ends while the CI runs: the review is sent at once."""
        self._controlli(A, "in_progress", None)
        self.agente.azioni = [self._esegue]
        lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        [ev] = self.eventi()
        return ev

    def test_ci_finita_non_aspetta_la_catena_al_lavoro(self) -> None:
        # 29/12/2026, tecnigrafo#1329: the CI ended during the review sent
        # before it; «CI finita» waited for the lock of the chain until the 15
        # minutes of its job, with a runner busy for nothing.
        self._fino_alla_revisione()
        self._controlli(A)
        self.amb.cfg["limiti"] = dict(self.amb.cfg["limiti"], ci_attesa_blocco_secondi=0.2)
        inizio = time.monotonic()
        with self.amb.stato.blocco(f"catena-{REPO}-10"):
            [riga] = ci.gestisci(self.amb, {"repo": REPO, "sha": A, "pr": 20})
        self.assertLess(time.monotonic() - inizio, 5)
        self.assertIn("un lavoro è in corso sulla catena #10", riga)
        self.assertEqual(self.eventi(), [])
        # With the chain free it works as before.
        self.assertIn("nessun lavoro in attesa", ci.gestisci(self.amb, {"repo": REPO, "sha": A, "pr": 20})[0])

    def test_ci_finita_aspetta_il_lavoro_che_sta_finendo(self) -> None:
        # The job has written its wait for the CI and is about to free the
        # chain: the event that arrives now must not be lost.
        self.amb.cfg["repository"][REPO]["revisione_subito"] = False
        self._fino_alla_revisione_spenta()
        self._controlli(A)
        libera = threading.Timer(0.3, self._rilascia)
        self._tieni()
        libera.start()
        self.addCleanup(libera.cancel)
        [riga] = ci.gestisci(self.amb, {"repo": REPO, "sha": A, "pr": 20})
        libera.join()
        self.assertNotIn("un lavoro è in corso", riga)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"]), ("revisione", 1))

    def _fino_alla_revisione_spenta(self) -> None:
        self._controlli(A, "in_progress", None)
        self.agente.azioni = [self._esegue]
        lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertEqual(self.eventi(), [])
        self.assertEqual(self.marcatori(20)[-1].stato, "attesa-ci")

    def _tieni(self) -> None:
        self._presa = self.amb.stato.blocco(f"catena-{REPO}-10")
        self._presa.__enter__()

    def _rilascia(self) -> None:
        self._presa.__exit__(None, None, None)

    def test_la_revisione_parte_con_la_ci_in_corso(self) -> None:
        ev = self._fino_alla_revisione()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"], ev["sha"]), ("revisione", 1, "claude", A))
        self.assertEqual(ev["opzioni"], {"anticipata": 1})
        last = self.marcatori(20)[-1]
        self.assertEqual((last.id, last.stato), ("10-esecuzione-g0", "concluso"))
        # The CI that finishes meanwhile finds nobody waiting, and sends nothing.
        self._controlli(A)
        self.assertIn("nessun lavoro in attesa", ci.gestisci(self.amb, {"repo": REPO, "sha": A, "pr": 20})[0])
        self.assertEqual(self.eventi(), [])
        self.assertNotIn("pronta", self.gh.etichette_di(REPO, 20))

    def test_il_revisore_sa_che_la_ci_e_in_corso(self) -> None:
        ev = self._fino_alla_revisione()
        self.agente.azioni = [self._rivede(1)]
        lavoro.esegui(self.amb, ev)
        self.assertIn(testi.ANTICIPATA.strip(), self.agente.lavori[-1].prompt)
        self.assertNotIn(testi.ANTICIPATA.strip(), self.agente.lavori[0].prompt)

    def test_senza_bloccanti_e_ci_verde_pronta_subito(self) -> None:
        ev = self._fino_alla_revisione()
        self._controlli(A)
        self.agente.azioni = [self._rivede(1)]
        self.assertIn("pronta", lavoro.esegui(self.amb, ev))
        self.assertIn("pronta", self.gh.etichette_di(REPO, 20))
        self.assertEqual(self.marcatori(20)[-1].stato, "concluso")
        self.assertEqual(self.eventi(), [])

    def test_senza_bloccanti_aspetta_la_ci_per_pronta(self) -> None:
        ev = self._fino_alla_revisione()
        self.agente.azioni = [self._rivede(1)]
        self.assertIn("attesa CI", lavoro.esegui(self.amb, ev))
        self.assertNotIn("pronta", self.gh.etichette_di(REPO, 20))
        last = self.marcatori(20)[-1]
        self.assertEqual((last.id, last.stato, last.sha), ("10-revisione-g1", "attesa-ci", A))
        self.assertEqual(self.eventi(), [])
        # Still running: nothing new, and no second review.
        self.assertIn("CI in-corso", ci.gestisci(self.amb, {"repo": REPO, "sha": A, "pr": 20})[0])
        self.assertEqual(self.eventi(), [])
        # Green: pronta, once.
        self._controlli(A)
        self.assertIn("pronta dopo la revisione", ci.gestisci(self.amb, {"repo": REPO, "sha": A, "pr": 20})[0])
        self.assertIn("pronta", self.gh.etichette_di(REPO, 20))
        self.assertEqual(self.marcatori(20)[-1].stato, "concluso")
        self.assertEqual(self.notifiche[-1][0], "PR pronta")
        n = len(self.gh.comments[(REPO, 20)])
        self.assertIn("nessun lavoro in attesa", ci.gestisci(self.amb, {"repo": REPO, "sha": A, "pr": 20})[0])
        self.assertEqual(len(self.gh.comments[(REPO, 20)]), n)

    def test_senza_bloccanti_e_ci_rossa_corregge_l_esecutore(self) -> None:
        ev = self._fino_alla_revisione()
        # Red already when the review ends: the correction leaves at once.
        self._controlli(A, esito="failure")
        self.gh.aggiungi_etichetta(REPO, 20, "pronta")  # an agent that put it by mistake
        self.agente.azioni = [self._rivede(1)]
        lavoro.esegui(self.amb, ev)
        self.assertNotIn("pronta", self.gh.etichette_di(REPO, 20))
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"]), ("correzioni-ci", 1, "codex"))
        # The correction is reviewed again, at once, as round 2.
        self._controlli(B, "in_progress", None)
        self.agente.azioni = [self._pubblica(B)]
        lavoro.esegui(self.amb, ev)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["sha"]), ("revisione", 2, B))

    def test_con_bloccanti_le_correzioni_non_aspettano_la_ci(self) -> None:
        ev = self._fino_alla_revisione()
        self.agente.azioni = [self._rivede(1, bloccanti=2)]
        lavoro.esegui(self.amb, ev)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"]), ("correzioni", 1, "codex"))
        # The CI of the old commit, red, starts nothing more.
        self._controlli(A, esito="failure")
        self.assertIn("nessun lavoro in attesa", ci.gestisci(self.amb, {"repo": REPO, "sha": A, "pr": 20})[0])
        self.assertEqual(self.eventi(), [])
        # After the corrections round 2 starts at once, and ends with pronta.
        self._controlli(B, "in_progress", None)
        self.agente.azioni = [self._pubblica(B)]
        lavoro.esegui(self.amb, ev)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"]), ("revisione", 2))
        self._controlli(B)
        self.agente.azioni = [self._rivede(2)]
        self.assertIn("pronta", lavoro.esegui(self.amb, ev))
        self.assertIn("pronta", self.gh.etichette_di(REPO, 20))

    def test_ci_gia_verde_alla_fine_del_lavoro_come_prima(self) -> None:
        self._controlli(A)
        self.agente.azioni = [self._esegue]
        lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"]), ("revisione", 1))
        self.assertEqual(ev["opzioni"], {})

    def test_i_riferimenti_aspettano_la_ci(self) -> None:
        rcfg = dict(self.amb.cfg["repository"][REPO], senza_revisione=["riferimenti"])
        self.amb.cfg["repository"] = dict(self.amb.cfg["repository"], **{REPO: rcfg})
        self.gh.nuova_issue(REPO, 10, ["agente:codex", "riferimenti", "media"], "[R20] prova")
        self._controlli(A, "in_progress", None)
        self.agente.azioni = [self._esegue]
        lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertEqual(self.eventi(), [])
        self.assertEqual(self.marcatori(20)[-1].stato, "attesa-ci")

    def test_una_catena_ferma_non_va_in_revisione(self) -> None:
        self._controlli(A, "in_progress", None)

        def esegue(let, lav):
            self._esegue(let, lav)
            self.gh.aggiungi_etichetta(REPO, 20, "ferma")
        self.agente.azioni = [esegue]
        lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertEqual(self.eventi(), [])

    def test_evento_ripetuto_una_sola_revisione(self) -> None:
        ev = self._fino_alla_revisione()
        n = len(self.gh.comments[(REPO, 20)])
        ci.gestisci(self.amb, {"repo": REPO, "sha": A, "pr": 20})
        self.assertEqual(self.eventi(), [])
        self.assertEqual(len(self.gh.comments[(REPO, 20)]), n)
        self.assertEqual(ev["ruolo"], "revisione")

    def test_salute_guarda_la_ci_di_una_revisione_in_attesa(self) -> None:
        ev = self._fino_alla_revisione()
        self.agente.azioni = [self._rivede(1)]
        lavoro.esegui(self.amb, ev)
        self._controlli(A)
        self.amb.ora = lambda: dt.datetime(2026, 12, 20, 6, 0, tzinfo=dt.timezone.utc)
        report = salute.controlla(self.amb, cred=None)
        self.assertTrue(any("CI controllata" in a for a in report["azioni"]), report["azioni"])
        self.assertIn("pronta", self.gh.etichette_di(REPO, 20))

    def test_spento_la_revisione_aspetta_il_verde(self) -> None:
        self.amb.cfg["repository"][REPO]["revisione_subito"] = False
        self._controlli(A, "in_progress", None)
        self.agente.azioni = [self._esegue]
        lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertEqual(self.eventi(), [])
        self.assertEqual(self.marcatori(20)[-1].stato, "attesa-ci")
