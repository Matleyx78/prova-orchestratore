"""Tests of the issue «Stato della macchina» and of /riavvia."""

from __future__ import annotations

import datetime as dt
import importlib.util
import pathlib
import unittest

from supervisore import panoramica, protocollo, salute, vetrina
from tests.test_supervisore import REPO, Base

PRIVATO = "Matleyx78/macchina-catena"
ROOT = pathlib.Path(__file__).resolve().parents[2]


def marker(**kw) -> protocollo.Marcatore:
    base = dict(id="10-esecuzione-g0", catena=f"{REPO}#10", ruolo="esecuzione", giro=0,
                agente="codex", esecutore="codex", stato="avviato")
    base.update(kw)
    return protocollo.Marcatore(**base)


class VetrinaTest(Base):
    def test_chi_lavora_su_cosa(self) -> None:
        gh = self.gh
        gh.runner = {"queued": 2, "in_progress": 1}
        gh.nuova_issue(REPO, 11, ["agente:claude", "pacchetto", "decisione"], "[P31] altra")
        gh.nuova_issue(REPO, 12, ["agente:codex", "pacchetto", "ferma"], "[P32] ferma")
        gh.nuova_pr(REPO, 20, 10, "a" * 40)
        gh.commento_di(REPO, 20, marker(pr=20, ruolo="revisione", giro=2, agente="claude", id="10-revisione-g2").testo())
        self.amb.stato.sospendi("codex", dt.datetime(2026, 12, 20, 17, 0, tzinfo=dt.timezone.utc), "limite")
        self.amb.ora = lambda: dt.datetime(2026, 12, 20, 0, 30, tzinfo=dt.timezone.utc)

        self.assertTrue(vetrina.aggiorna(self.amb, {"credenziali": {"claude": {"ok": True}}}, "prova"))
        [(key, issue)] = [(k, i) for k, i in gh.issues.items() if k[0] == PRIVATO]
        body = issue["body"]
        self.assertEqual(issue["title"], vetrina.TITOLO)
        self.assertIn("revisione giro 2 (PR #20) | claude", body)
        self.assertIn("2 job in coda, 1 in corso", body)
        self.assertIn("**Decisioni** (1)", body)
        self.assertIn("**Ferme** (1)", body)
        self.assertIn("`/riavvia`", body)
        self.assertIn("| codex | sospeso fino alle 18:00 |", body)
        self.assertIn("| claude | ok | ok |", body)

        # Same issue the next time, never a second one.
        vetrina.aggiorna(self.amb, {}, "di nuovo")
        self.assertEqual(len([k for k in gh.issues if k[0] == PRIVATO]), 1)

    def test_nessuno_al_lavoro(self) -> None:
        vetrina.aggiorna(self.amb, {}, "prova")
        [issue] = [i for k, i in self.gh.issues.items() if k[0] == PRIVATO]
        self.assertIn("Nessun agente al lavoro.", issue["body"])
        self.assertIn("Niente.", issue["body"])

    def test_la_pausa_si_vede_in_testa(self) -> None:
        self.amb.stato.metti_in_pausa(dt.datetime(2026, 12, 29, 9, 30, tzinfo=dt.timezone.utc), "installazione")
        vetrina.aggiorna(self.amb, {}, "prova")
        [issue] = [i for k, i in self.gh.issues.items() if k[0] == PRIVATO]
        self.assertIn("**Macchina in pausa** dal 29/12 10:30 (installazione)", issue["body"])
        self.assertIn("pausa off", issue["body"])
        self.amb.stato.togli_pausa()
        vetrina.aggiorna(self.amb, {}, "prova")
        self.assertNotIn("Macchina in pausa", issue["body"])

    def test_le_issue_mai_partite_non_costano_richieste(self) -> None:
        # The opening of a stage: many issues, none with a comment.
        self.gh.commento_di(REPO, 10, marker().testo())
        self.gh.richieste = 0
        prima = [v.issue for v in panoramica.leggi(self.amb)]
        costo = self.gh.richieste
        for n in range(100, 150):
            self.gh.nuova_issue(REPO, n, ["agente:claude", "pacchetto"])
        self.gh.richieste = 0
        voci = panoramica.leggi(self.amb)
        self.assertEqual(self.gh.richieste, costo)
        self.assertEqual(len(voci), len(prima) + 50)
        self.assertEqual([v.ultimo.stato for v in voci if v.issue == 10], ["avviato"])

    def test_durata(self) -> None:
        self.assertEqual(vetrina.durata(5), "5 min")
        self.assertEqual(vetrina.durata(125), "2 h 5 min")
        self.assertEqual(vetrina.durata(60 * 72), "3 giorni")


class IssueFermaDaGiorniTest(Base):
    """A chain resumed on an old pull request: the machine writes there, and
    for GitHub the issue has not been updated for days (tecnigrafo#1216)."""

    A = "a" * 40

    def setUp(self) -> None:
        super().setUp()
        self.gh.nuova_pr(REPO, 20, 10, self.A)
        self._vecchia(10)

    def _vecchia(self, n: int) -> None:
        self.gh.issues[(REPO, n)]["updated_at"] = "2026-12-11T10:00:00Z"

    def _marcatore(self, **kw) -> None:
        self.gh.commento_di(REPO, 20, marker(**{**dict(
            id="10-revisione-g3", pr=20, ruolo="revisione", giro=3, agente="claude", sha=self.A), **kw}).testo())

    def _lette(self) -> list[int]:
        return [v.issue for v in panoramica.leggi(self.amb)]

    def test_si_vede_chi_lavora(self) -> None:
        self._marcatore()
        vetrina.aggiorna(self.amb, {}, "prova")
        [issue] = [i for k, i in self.gh.issues.items() if k[0] == PRIVATO]
        self.assertIn("revisione giro 3 (PR #20) | claude", issue["body"])

    def test_salute_rimanda_un_lavoro_caduto(self) -> None:
        self._marcatore()
        self.amb.ora = lambda: dt.datetime(2026, 12, 20, 3, 0, tzinfo=dt.timezone.utc)
        rep = salute.controlla(self.amb, cred=None)
        self.assertIn("10-revisione-g3 rimandato", rep["azioni"][0])
        [ev] = self.eventi()
        self.assertEqual((ev["issue"], ev["pr"], ev["ruolo"], ev["giro"]), (10, 20, "revisione", 3))

    def test_salute_ricontrolla_la_ci(self) -> None:
        self._marcatore(id="10-correzioni-g1", ruolo="correzioni", giro=1, agente="codex", stato="attesa-ci")
        self.gh.controlli(REPO, self.A, *((n, "completed", "success") for n in
                                          self.amb.cfg["repository"][REPO]["controlli_attesi"]))
        self.amb.ora = lambda: dt.datetime(2026, 12, 20, 1, 0, tzinfo=dt.timezone.utc)
        rep = salute.controlla(self.amb, cred=None)
        self.assertIn("verde, revisione 1", rep["azioni"][0])

    def test_una_volta_sola(self) -> None:
        self.assertEqual(self._lette(), [10])
        self.gh.commento_di(REPO, 10, "nota")
        self.assertEqual(self._lette(), [10])

    def test_ferma_da_giorni_anche_la_pr(self) -> None:
        self._vecchia(20)
        self.assertEqual(self._lette(), [])

    def test_numeri_che_non_sono_issue_aperte(self) -> None:
        # Closed, a pull request, not there: the others are read all the same.
        self.gh.nuova_issue(REPO, 11, ["agente:codex"])
        self._vecchia(11)
        self.gh.issues[(REPO, 11)]["state"] = "closed"
        for pr, n in ((21, 11), (22, 20), (23, 999)):
            self.gh.nuova_pr(REPO, pr, n, "b" * 40)
        self.assertEqual(self._lette(), [10])


def _riavvia():
    spec = importlib.util.spec_from_file_location("riavvia", ROOT / "scripts" / "riavvia.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class RiavviaTest(unittest.TestCase):
    def setUp(self) -> None:
        self.r = _riavvia()

    def test_ultimo_lavoro_fermo(self) -> None:
        kind, ev = self.r.scegli(REPO, 10, 20, {"agente:codex", "ferma"},
                                 [marker(stato="concluso"), marker(id="10-correzioni-g1", ruolo="correzioni",
                                                                   giro=1, pr=20, stato="interrotto")], "")
        self.assertEqual(kind, "lavoro")
        self.assertEqual((ev["ruolo"], ev["giro"], ev["pr"]), ("correzioni", 1, 20))
        self.assertEqual(ev["opzioni"], {"id": "10-correzioni-g1", "riavvio": 1})
        self.assertLessEqual(len(ev), 10)

    def test_attesa_ci(self) -> None:
        kind, ev = self.r.scegli(REPO, 10, 20, {"agente:codex"},
                                 [marker(stato="attesa-ci", pr=20, sha="b" * 40)], "")
        self.assertEqual((kind, ev["sha"]), ("ci", "b" * 40))

    def test_senza_marcatori_e_decisione_e_concluso(self) -> None:
        kind, ev = self.r.scegli(REPO, 10, None, {"agente:claude"}, [], "perché sì")
        self.assertEqual((kind, ev["ruolo"], ev["agente"], ev["motivo"]), ("lavoro", "esecuzione", "claude", "perché sì"))
        kind, msg = self.r.scegli(REPO, 10, None, {"agente:claude", "decisione"}, [], "")
        self.assertEqual(kind, "niente")
        self.assertIn("Decisione del responsabile", msg)
        kind, msg = self.r.scegli(REPO, 10, None, {"agente:claude"}, [marker(stato="concluso")], "")
        self.assertEqual(kind, "niente")


if __name__ == "__main__":
    unittest.main()
