"""Tests of the issue «Stato della macchina» and of /riavvia."""

from __future__ import annotations

import datetime as dt
import importlib.util
import pathlib
import unittest

from supervisore import protocollo, vetrina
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

    def test_durata(self) -> None:
        self.assertEqual(vetrina.durata(5), "5 min")
        self.assertEqual(vetrina.durata(125), "2 h 5 min")
        self.assertEqual(vetrina.durata(60 * 72), "3 giorni")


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
