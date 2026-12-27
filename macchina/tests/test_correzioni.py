"""Pull requests that close no issue: corrections of the specs written by a
package that stopped on a gap; and reviews of the interfaces, without a pull
request (Tecnigrafo, docs/agenti/catena.md)."""

from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from supervisore import catena, ci, lavoro, protocollo, salute, testi, vetrina
from tests.test_supervisore import REPO, T0, Base

RADICE = pathlib.Path(__file__).resolve().parents[2]
CORREZIONE = "Revisione della correzione: da fare\n\nAvvia dopo il merge: #10\n"
VERBALE = ("Revisione di {}\n\nGiro di revisione: {}\n\n"
           "Verbale della revisione della correzione\n\n{}")


class CorrezioneTest(Base):
    def _pr(self, n: int, sha: str, body: str = CORREZIONE) -> dict:
        pr = self.gh.nuova_pr(REPO, n, 10, sha, f"ramo-{n}")
        pr["body"] = body
        return pr

    def _verde(self, sha: str) -> None:
        self.gh.controlli(REPO, sha, *((n, "completed", "success") for n in
                          self.amb.cfg["repository"][REPO]["controlli_attesi"]))

    def _unisci(self, n: int) -> None:
        self.gh.issues[(REPO, n)].update(state="closed", merged_at=self.gh.now())

    def _esegui(self, *azioni, **ev) -> str:
        self.agente.azioni = list(azioni)
        base = dict(pr=None, ruolo="esecuzione", giro=0, agente="codex")
        base.update({k: v for k, v in ev.items() if k in base})
        opz = {k: v for k, v in ev.items() if k not in base}
        return lavoro.esegui(self.amb, lavoro.evento(REPO, 10, base["pr"], base["ruolo"], base["giro"],
                                                     base["agente"], None, "motivo", **opz))

    def _fino_alla_correzione(self) -> None:
        """#10 stops on a gap; after the decision Codex writes the correction #20."""
        def si_ferma(let, lav):
            self.gh.aggiungi_etichetta(REPO, 10, "decisione")
            let.esito = {"stato": "decisione"}

        def corregge(let, lav):
            self.gh.togli_etichetta(REPO, 10, "decisione")
            self._pr(20, "a" * 40)
            let.esito = {"stato": "finito", "sha": "a" * 40}
        self.assertIn("decisione", self._esegui(si_ferma))
        self.gh.controlli(REPO, "a" * 40, ("test", "in_progress", None))
        self.assertIn("attesa CI", self._esegui(corregge, ruolo="ripresa", id="10-ripresa-1"))

    def _rivista(self) -> None:
        def rivede(let, lav):
            self.gh.commento_di(REPO, 20, VERBALE.format("Claude", 1, "Nessuna segnalazione."))
            let.esito = {"stato": "finito"}
        self._verde("a" * 40)
        ci.gestisci(self.amb, {"repo": REPO, "sha": "a" * 40, "pr": 20})
        [ev] = self.eventi()
        self.assertEqual((ev["issue"], ev["pr"], ev["ruolo"], ev["agente"]), (10, 20, "revisione", "claude"))
        self.agente.azioni = [rivede]
        self.assertIn("pronta", lavoro.esegui(self.amb, ev))
        self.assertIn("pronta", self.gh.etichette_di(REPO, 20))

    def test_dalla_decisione_al_pacchetto(self) -> None:
        self._fino_alla_correzione()
        self._rivista()
        self.assertIn("su una riga a sé", self.agente.lavori[-1].prompt)
        # Not merged yet: a second start of the package does nothing.
        self.assertIn("già fatto", self._esegui())
        self._unisci(20)

        def realizza(let, lav):
            self.assertIsNone(lav.ramo)  # from main, not from the correction
            self.gh.nuova_pr(REPO, 30, 10, "b" * 40)
            let.esito = {"stato": "finito", "sha": "b" * 40}
        self.assertIn("attesa CI", self._esegui(realizza, dopo=20))
        self.assertEqual(self.marcatori(30)[-1].id, "10-esecuzione-dopo-20")
        # The same merge again (Dopo il merge re-run): nothing.
        self.assertIn("già fatto", self._esegui(dopo=20))
        self._verde("b" * 40)
        ci.gestisci(self.amb, {"repo": REPO, "sha": "b" * 40, "pr": 30})
        [ev] = self.eventi()
        self.assertEqual((ev["pr"], ev["ruolo"], ev["giro"]), (30, "revisione", 1))

    def test_salute_non_rimanda_la_ripresa_dopo_il_merge(self) -> None:
        self._fino_alla_correzione()
        self._rivista()
        for unita in (False, True):
            with self.subTest(unita=unita):
                if unita:
                    self._unisci(20)
                self.amb.ora = lambda: T0 + dt.timedelta(hours=6)
                salute.controlla(self.amb, cred=None)
                self.assertEqual(self.eventi(), [])

    def test_salute_rimanda_una_ripresa_caduta(self) -> None:
        self.gh.commento_di(REPO, 10, protocollo.Marcatore(
            id="10-ripresa-1", catena=f"{REPO}#10", ruolo="ripresa", giro=0, agente="codex",
            esecutore="codex", stato="avviato").testo())
        self.amb.ora = lambda: T0 + dt.timedelta(hours=6)
        salute.controlla(self.amb, cred=None)
        [ev] = self.eventi()
        self.assertEqual(ev["opzioni"]["id"], "10-ripresa-1")

    def test_correzione_con_la_pr_del_pacchetto_gia_aperta(self) -> None:
        self.gh.nuova_pr(REPO, 15, 10, "c" * 40)
        self._fino_alla_correzione()
        self.assertEqual(self.marcatori(20)[-1].pr, 20)
        self._rivista()
        self._unisci(20)

        def riprende(let, lav):
            self.assertEqual(lav.ramo, "ramo")  # the pull request of the package
            self.gh.push(REPO, 15, "d" * 40)
            let.esito = {"stato": "finito", "sha": "d" * 40}
        self.assertIn("attesa CI", self._esegui(riprende, dopo=20))
        self.assertEqual(self.marcatori(15)[-1].sha, "d" * 40)

    def test_correzione_aperta_prima_di_una_caduta(self) -> None:
        # The first run opened the correction and died before its last marker.
        self.gh.commento_di(REPO, 10, protocollo.Marcatore(
            id="10-ripresa-1", catena=f"{REPO}#10", ruolo="ripresa", giro=0, agente="codex",
            esecutore="codex", stato="avviato").testo())
        self._pr(20, "a" * 40)
        self.amb.ora = lambda: T0 + dt.timedelta(hours=6)
        self.gh.controlli(REPO, "a" * 40, ("test", "in_progress", None))

        def finito(let, lav):
            let.esito = {"stato": "finito", "sha": "a" * 40}
        self.assertIn("attesa CI", self._esegui(finito, ruolo="ripresa", id="10-ripresa-1"))

    def test_correzione_di_un_altra_catena(self) -> None:
        # #11 wrote a correction that also starts #10: #10 does not work on it.
        self.gh.nuova_issue(REPO, 11, ["agente:codex", "pacchetto", "media"], "[P21]")
        self._pr(20, "a" * 40, CORREZIONE + "Avvia dopo il merge: #11\n")
        self.gh.commento_di(REPO, 20, protocollo.Marcatore(
            id="11-ripresa-1", catena=f"{REPO}#11", ruolo="ripresa", giro=0, agente="codex", pr=20,
            esecutore="codex", stato="attesa-ci", sha="a" * 40).testo())
        self.assertIsNone(catena.leggi(self.gh, REPO, 10, "Matleyx78").pr)
        self.assertIsNone(catena.correzione_aperta(self.gh, REPO, 10, "Matleyx78", "2026-12-20T00:00:00Z"))
        self.assertEqual(catena.leggi(self.gh, REPO, 11, "Matleyx78").numero_pr, 20)
        self._verde("a" * 40)
        ci.gestisci(self.amb, {"repo": REPO, "sha": "a" * 40, "pr": 20})
        self.assertEqual([e["issue"] for e in self.eventi()], [11])

    def test_riferimenti_e_citazioni_non_sono_correzioni(self) -> None:
        for body in ("Closes #9\n\nAvvia dopo il merge: #10", "Come «Avvia dopo il merge: #10» dice.", ""):
            with self.subTest(body=body):
                self.assertFalse(catena.corregge({"body": body}, 10))
        self.assertEqual(catena.issue_della_pr({"body": "Closes #9\n\nAvvia dopo il merge: #10"}), [9])

    def test_correzione_dei_riferimenti_si_rivede(self) -> None:
        rcfg = dict(self.amb.cfg["repository"][REPO], senza_revisione=["riferimenti"])
        self.amb.cfg["repository"] = dict(self.amb.cfg["repository"], **{REPO: rcfg})
        self.gh.nuova_issue(REPO, 10, ["agente:codex", "riferimenti", "media"], "[R20]")
        self._fino_alla_correzione()
        self._rivista()

    def test_dopo_con_la_catena_al_lavoro_o_mai_partita(self) -> None:
        def realizza(let, lav):
            self.gh.nuova_pr(REPO, 30, 10, "b" * 40)
            let.esito = {"stato": "finito", "sha": "b" * 40}
        self.gh.controlli(REPO, "b" * 40, ("test", "in_progress", None))
        # Never started: the usual id, so that liberati.yml does not start it twice.
        self.assertIn("10-esecuzione-g0: attesa CI", self._esegui(realizza, dopo=20))
        self.assertIn("sta già lavorando", self._esegui(dopo=21))
        with self.assertRaises(lavoro.Rifiuto):
            self._esegui(dopo="20")

    def test_verbale_chiesto_solo_quando_serve(self) -> None:
        campi = dict(issue=10, repo=REPO, pr=20, giro=1, agente="Claude", sha="", preverifica="x",
                     modello="m", impegno="high")
        self.assertIn("«Verbale della revisione della correzione»",
                      testi.prompt("revisione", CORREZIONE, **campi))
        self.assertNotIn("Verbale", testi.prompt("revisione", "Closes #10", **campi))



class RiapertaTest(Base):
    """An issue reopened after the merge of its pull request, for a second
    round (#1225 of Tecnigrafo, 27/12/2026)."""

    _verde = CorrezioneTest._verde
    _unisci = CorrezioneTest._unisci
    _esegui = CorrezioneTest._esegui

    def _riaperta(self, stato: str, unita: bool = True) -> None:
        """#10 done with the pull request #30, whose last transition is ``stato``."""
        def realizza(let, lav):
            self.gh.nuova_pr(REPO, 30, 10, "b" * 40)
            let.esito = {"stato": "finito", "sha": "b" * 40}
        self.gh.controlli(REPO, "b" * 40, ("test", "in_progress", None))
        self.assertIn("attesa CI", self._esegui(realizza))
        last = self.marcatori(30)[-1]
        self.assertEqual((last.stato, self.marcatori(10)[-1].stato), ("attesa-ci", "avviato"))
        if stato != "attesa-ci":
            self.gh.commento_di(REPO, 30, last.con(stato=stato).testo())
        if unita:
            self._unisci(30)
        else:
            self.gh.issues[(REPO, 30)]["state"] = "closed"
        self._verde("b" * 40)
        self.amb.ora = lambda: T0 + dt.timedelta(hours=6)

    def _secondo_giro(self, let, lav) -> None:
        self.assertIsNone(lav.ramo)  # from main
        self.gh.nuova_pr(REPO, 50, 10, "d" * 40)
        self.gh.controlli(REPO, "d" * 40, ("test", "in_progress", None))
        let.esito = {"stato": "finito", "sha": "d" * 40}

    def test_salute_non_la_fa_ripartire(self) -> None:
        # Also merged before the end of its CI, or closed without a merge.
        for stato, unita in (("concluso", True), ("attesa-ci", True), ("concluso", False)):
            with self.subTest(stato=stato, unita=unita):
                self.setUp()
                self._riaperta(stato, unita)
                before = len(self.gh.comments[(REPO, 30)])
                rep = salute.controlla(self.amb, cred=None)
                self.assertEqual((rep["azioni"], self.eventi()), ([], []))
                self.assertEqual(len(self.gh.comments[(REPO, 30)]), before)

    def test_riparte_con_avvia_dopo_il_merge(self) -> None:
        for stato in ("concluso", "attesa-ci"):
            with self.subTest(stato=stato):
                self.setUp()
                self._riaperta(stato)
                self.assertIn("attesa CI", self._esegui(self._secondo_giro, dopo=40))
                self.assertEqual(self.marcatori(50)[-1].id, "10-esecuzione-dopo-40")
                self.assertIn("già fatto", self._esegui(dopo=40))

    def test_riparte_se_lo_chiede_il_responsabile(self) -> None:
        self._riaperta("concluso")
        self.assertIn("già fatto", self._esegui())
        self.assertIn("attesa CI", self._esegui(self._secondo_giro, riavvio=1))
        self.assertEqual(self.marcatori(50)[-1].tentativo, 2)

    def test_salute_rimanda_il_secondo_giro_caduto(self) -> None:
        self._riaperta("concluso")
        self.gh.commento_di(REPO, 10, protocollo.Marcatore(
            id="10-esecuzione-dopo-40", catena=f"{REPO}#10", ruolo="esecuzione", giro=0,
            agente="codex", esecutore="codex", stato="avviato").testo())
        salute.controlla(self.amb, cred=None)
        [ev] = self.eventi()
        self.assertEqual(ev["opzioni"]["id"], "10-esecuzione-dopo-40")

    def test_salute_non_guarda_le_pr_di_altri(self) -> None:
        # A closed pull request without a marker of the chain ends nothing.
        self.gh.commento_di(REPO, 10, protocollo.Marcatore(
            id="10-esecuzione-g0", catena=f"{REPO}#10", ruolo="esecuzione", giro=0,
            agente="codex", esecutore="codex", stato="avviato").testo())
        self.gh.nuova_pr(REPO, 30, 10, "b" * 40)
        self._unisci(30)
        self.amb.ora = lambda: T0 + dt.timedelta(hours=6)
        salute.controlla(self.amb, cred=None)
        self.assertEqual(len(self.eventi()), 1)


class InterfacceTest(Base):
    def test_verbale_senza_pull_request(self) -> None:
        def rivede(let, lav):
            self.gh.commento_di(REPO, 10, "Verbale della revisione delle interfacce")
            self.gh.aggiungi_etichetta(REPO, 10, "pronta")
            let.esito = {"stato": "finito"}
        self.agente.azioni = [rivede]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("pronta senza pull request", out)
        self.assertEqual(self.marcatori(10)[-1].stato, "concluso")
        self.assertEqual(self.eventi(), [])
        from supervisore import panoramica
        self.assertIn("issue da chiudere", vetrina.componi(self.amb, panoramica.leggi(self.amb), {}, {}, "t"))

    def test_senza_pronta_resta_incompleto(self) -> None:
        def niente(let, lav):
            let.esito = {"stato": "finito"}
        self.agente.azioni = [niente]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("escalation", out)


class ScriptTest(unittest.TestCase):
    def test_avvia_manda_dopo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = pathlib.Path(tmp)
            (t / "gh").write_text(
                "#!/bin/bash\ncase \"$*\" in\n"
                f"  *dispatches*) cat > {t}/mandato ;;\n"
                "  *labels\\[*) echo codex ;;\n  *labels*) printf '%b' \"$ETICHETTE\" ;;\nesac\n")
            (t / "python3").write_text("#!/bin/bash\nexit 0\n")  # no dependency to wait for
            for f in ("gh", "python3"):
                (t / f).chmod(0o755)
            env = {"PATH": f"{t}:{os.environ['PATH']}", "GH_TOKEN": "x", "MOTORE_CATENA": "locale"}
            for extra, atteso in (({"DOPO_PR": "20"}, {"dopo": 20}), ({}, {})):
                with self.subTest(extra=extra):
                    subprocess.run(["bash", str(RADICE / "scripts/avvia.sh"), "10", "motivo"], check=True,
                                   env=dict(env, ETICHETTE="agente:codex\\n", **extra), capture_output=True)
                    self.assertEqual(json.loads((t / "mandato").read_text())["client_payload"]["opzioni"], atteso)

    def test_riavvia_dalla_correzione(self) -> None:
        spec = importlib.util.spec_from_file_location("riavvia", RADICE / "scripts/riavvia.py")
        riavvia = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(riavvia)
        marker = protocollo.Marcatore(id="10-revisione-g1", catena=f"{REPO}#10", ruolo="revisione", giro=1,
                                      agente="claude", esecutore="codex", stato="interrotto", pr=20)
        pr = {"number": 20, "body": CORREZIONE, "labels": [], "pull_request": {}}
        commenti = {20: [{"id": 1, "created_at": "a", "body": marker.testo(), "user": {"login": "Matleyx78"}}]}
        for numero in ("20", "10"):
            mandati = []

            def call(method, path, token, body=None):
                if path.endswith("/dispatches"):
                    mandati.append(body["client_payload"])
                return {"labels": [], "body": ""} if path.endswith("/10") else (
                    [] if path.endswith("/labels") else pr)

            def pages(path, token):
                return [pr] if "pulls" in path else commenti.get(int(path.split("/")[-2]), [])
            with self.subTest(numero=numero), mock.patch.object(riavvia, "call", call), \
                    mock.patch.object(riavvia, "pages", pages), mock.patch("builtins.print"), \
                    mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": REPO, "GITHUB_TOKEN": "x",
                                                 "NUMERO": numero, "MACCHINA_DISPATCH_TOKEN": "y"}):
                self.assertEqual(riavvia.main(), 0)
                [ev] = mandati
                self.assertEqual((ev["issue"], ev["pr"], ev["ruolo"]), (10, 20, "revisione"))


if __name__ == "__main__":
    unittest.main()
