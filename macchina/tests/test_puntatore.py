"""Tests of the guard on the submodule pointer (tecnigrafo#1174, G19)."""

from __future__ import annotations

import importlib.util
import unittest
import urllib.error
from unittest import mock

from supervisore import lavoro, protocollo, puntatore, salute
from supervisore.github import ErroreGitHub
from tests.test_supervisore import REPO, ROOT, Base

SS = "Matleyx78/solid-space-prova"
DIPENDE = f"Testo.\n\n**Dipende da:** {SS}#1\n"
RIGA = f"**Sottomodulo di solid-space:** {'c' * 40} (chiude {SS}#1)\n"


class PuntatoreTest(Base):
    def setUp(self) -> None:
        super().setUp()
        self.issue = self.gh.issues[(REPO, 10)]
        self.issue["body"] = DIPENDE
        self.dip = self.gh.nuova_issue(SS, 1, ["pacchetto"], "[PS1] distanza")
        self.agente.azioni = [self._esegue]

    def _esegue(self, let, lav) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        let.esito = {"stato": "finito", "pr": 20, "sha": "a" * 40}

    def _unita(self, base: str = "main") -> None:
        self.dip["state"] = "closed"
        pr = self.gh.nuova_pr(SS, 2, 1, "c" * 40)
        pr.update(state="closed", merged_at="2026-12-20T00:00:00Z", base={"ref": base})

    def _ev(self, motivo: str = "", **opz) -> dict:
        return lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex", None, motivo, **opz)

    def _coda(self) -> list[dict]:
        return [e["evento"] for e in self.amb.stato.in_attesa()]

    # The four rows of the rule.

    def test_dipendenza_aperta_aspetta_anche_con_la_riga(self) -> None:
        self.issue["body"] = DIPENDE + RIGA
        self.assertIn("ancora aperta", lavoro.esegui(self.amb, self._ev()))
        self.assertEqual(self.agente.lavori, [])

    def test_unita_senza_riga_aspetta(self) -> None:
        self._unita()
        self.assertIn("manca la riga", lavoro.esegui(self.amb, self._ev()))
        self.assertEqual(self.agente.lavori, [])
        [m] = self.marcatori(10)
        self.assertEqual((m.stato, m.tentativo), ("in-coda", 1))
        self.assertIn("aspetta il puntatore", self.gh.comments[(REPO, 10)][0]["body"])
        self.assertEqual(len(self._coda()), 1)

    def test_unita_con_la_riga_parte(self) -> None:
        self._unita()
        self.issue["body"] = DIPENDE + RIGA
        self.assertIn("attesa CI", lavoro.esegui(self.amb, self._ev()))

    def test_chiusa_senza_pr_parte(self) -> None:
        self.dip["state"] = "closed"
        self.assertIn("attesa CI", lavoro.esegui(self.amb, self._ev()))

    def test_unita_in_un_altro_ramo_non_conta(self) -> None:
        self._unita(base="sviluppo")
        self.assertIn("attesa CI", lavoro.esegui(self.amb, self._ev()))

    # Repeated events, the queue, the restart.

    def test_un_commento_e_una_voce_con_eventi_ripetuti(self) -> None:
        self._unita()
        for ev in (self._ev("uno"), self._ev("due"), self._ev("tre", riavvio=1)):
            lavoro.esegui(self.amb, ev)
        self.assertEqual(len(self.gh.comments[(REPO, 10)]), 1)
        self.assertEqual(len(self._coda()), 1)
        self.assertEqual(self.agente.lavori, [])

    def test_salute_aspetta_e_poi_rimanda(self) -> None:
        self._unita()
        lavoro.esegui(self.amb, self._ev())
        rep = salute.controlla(self.amb, cred=None)
        self.assertEqual(self.eventi(), [])
        self.assertTrue(any("in coda per il puntatore" in a and "manca la riga" in a for a in rep["azioni"]))
        self.assertEqual(len(self.gh.comments[(REPO, 10)]), 1)
        self.issue["body"] = DIPENDE + RIGA
        salute.controlla(self.amb, cred=None)
        [ev] = self.eventi()
        self.assertEqual(self._coda(), [])
        self.assertIn("attesa CI", lavoro.esegui(self.amb, ev))
        # The wait used no attempt.
        self.assertEqual([m.tentativo for m in self.marcatori(10) if m.stato == "avviato"], [1])

    def test_doppio_avvio_una_sola_esecuzione(self) -> None:
        # The owner restarts by hand while the job is in the queue, then
        # «Salute» sends the copy of the queue: it must not run again.
        self._unita()
        lavoro.esegui(self.amb, self._ev(riavvio=1))
        self.issue["body"] = DIPENDE + RIGA
        self.assertIn("attesa CI", lavoro.esegui(self.amb, self._ev("a mano", riavvio=1)))
        salute.controlla(self.amb, cred=None)
        [ev] = [e for e in self.eventi() if e["ruolo"] == "esecuzione"]
        self.assertIn("già fatto", lavoro.esegui(self.amb, ev))
        self.assertEqual(len(self.agente.lavori), 1)

    def test_riavvio_di_un_lavoro_fermo_aspetta_e_riparte(self) -> None:
        self._unita()
        self.gh.commento_di(REPO, 10, protocollo.Marcatore(
            id="10-esecuzione-g0", catena=f"{REPO}#10", ruolo="esecuzione", giro=0, agente="codex",
            esecutore="codex", stato="interrotto", tentativo=1).testo())
        lavoro.esegui(self.amb, self._ev(riavvio=1))
        self.assertEqual((self.marcatori(10)[-1].stato, self.marcatori(10)[-1].tentativo), ("in-coda", 2))
        self.issue["body"] = DIPENDE + RIGA
        salute.controlla(self.amb, cred=None)
        [ev] = self.eventi()
        self.assertIn("attesa CI", lavoro.esegui(self.amb, ev))
        self.assertEqual([m.tentativo for m in self.marcatori(10) if m.stato == "avviato"], [2])

    def test_issue_chiusa_mentre_aspetta(self) -> None:
        lavoro.esegui(self.amb, self._ev())
        self.issue["state"] = "closed"
        rep = salute.controlla(self.amb, cred=None)
        self.assertEqual((self.eventi(), self._coda()), ([], []))
        self.assertTrue(any("issue chiusa" in a for a in rep["azioni"]))

    def test_coda_per_quota_guarda_anche_il_puntatore(self) -> None:
        self.amb.stato.metti_in_attesa(self._ev(), "quota")
        salute.controlla(self.amb, cred=None)
        self.assertEqual(self.eventi(), [])
        self.assertEqual(len(self._coda()), 1)

    # Reads that fail, and where the guard does not look.

    def test_lettura_fallita_aspetta(self) -> None:
        vera = self.gh.call
        for errore, testo in ((ErroreGitHub(404, "not found", "x"), "GitHub 404"),
                              (urllib.error.URLError("timed out"), "non risponde")):
            def call(method, path, body=None):
                if SS in path:
                    raise errore
                return vera(method, path, body)
            with self.subTest(testo), mock.patch.object(self.gh, "call", call):
                self.assertIn(testo, lavoro.esegui(self.amb, self._ev()))
                salute.controlla(self.amb, cred=None)
                self.assertEqual(self.eventi(), [])
                self.assertEqual(len(self._coda()), 1)
        self.assertEqual(self.agente.lavori, [])

    def test_elenco_delle_pr_non_letto_aspetta(self) -> None:
        # The issue is readable, the pull requests are not: never "no merge".
        self._unita()
        vera = self.gh.pages

        def pages(path):
            if path.startswith(f"/repos/{SS}/pulls"):
                raise ErroreGitHub(403, "not accessible", path)
            return vera(path)
        with mock.patch.object(self.gh, "pages", pages):
            self.assertIn("GitHub 403", lavoro.esegui(self.amb, self._ev()))
        self.assertEqual(self.agente.lavori, [])

    def test_non_usa_la_timeline(self) -> None:
        # G19, 24/12/2026: with the token of the supervisor the timeline hid
        # the pull request, and the agent started.
        self._unita()
        chieste = []
        vera = self.gh.pages
        with mock.patch.object(self.gh, "pages", lambda p: chieste.append(p) or vera(p)):
            lavoro.esegui(self.amb, self._ev())
        self.assertFalse([p for p in chieste if "timeline" in p])

    def test_ripresa_dopo_una_decisione_aspetta_una_volta(self) -> None:
        # The state left by the failed test on #176: job closed with a
        # decision, then restarted by the owner without the line.
        self._unita()
        self.gh.commento_di(REPO, 10, protocollo.Marcatore(
            id="10-esecuzione-g0", catena=f"{REPO}#10", ruolo="esecuzione", giro=0, agente="codex",
            esecutore="codex", stato="concluso", tentativo=1).testo())
        self.assertIn("manca la riga", lavoro.esegui(self.amb, self._ev(riavvio=1)))
        self.issue["body"] = DIPENDE + RIGA
        salute.controlla(self.amb, cred=None)
        [ev] = self.eventi()
        self.assertIn("attesa CI", lavoro.esegui(self.amb, ev))

    def test_spenta_senza_configurazione(self) -> None:
        for sub in ({"repository": "", "riga": "x"}, None):
            rcfg = dict(self.amb.cfg["repository"][REPO], sottomodulo=sub)
            self.assertEqual(puntatore.attese(self.gh, rcfg, REPO, DIPENDE), [])

    def test_revisione_e_dipendenze_di_casa_non_aspettano(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)

        def rivede(let, lav):
            self.gh.commento_di(REPO, 20, "Revisione di Claude\n\nGiro di revisione: 1\n")
            let.esito = {"stato": "finito"}
        self.agente.azioni = [rivede]
        ev = lavoro.evento(REPO, 10, 20, "revisione", 1, "claude")
        self.assertIn("pronta", lavoro.esegui(self.amb, ev))
        rcfg = self.amb.cfg["repository"][REPO]
        self.assertEqual(puntatore.attese(self.gh, rcfg, REPO, "**Dipende da:** #10"), [])


class StessaRegolaTest(unittest.TestCase):
    """The guard and scripts/dipendenze.py read the text of an issue alike."""

    def test_testi(self) -> None:
        path = ROOT.parent / "scripts" / "dipendenze.py"
        spec = importlib.util.spec_from_file_location("dipendenze", path)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        riga = "Sottomodulo di solid-space"
        for testo in ("", DIPENDE, DIPENDE + RIGA, (DIPENDE + RIGA).replace("\n", "\r\n"),
                      f"**Dipende da:** #3, {SS}#1 (dopo #9), {SS}#1", f"Dipende da: {SS}#1",
                      "**Sottomodulo di solid-space:** da scrivere",
                      "vedi **Sottomodulo di solid-space:** " + "c" * 40):
            with self.subTest(testo):
                self.assertEqual(puntatore.dipendenze(testo, REPO), script.refs(testo, REPO))
                self.assertEqual(puntatore.ha_riga(testo, riga), bool(script.LINE_RE.search(testo)))


if __name__ == "__main__":
    unittest.main()
