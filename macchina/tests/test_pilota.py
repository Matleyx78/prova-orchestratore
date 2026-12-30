"""Tests of what the pilot in Tecnigrafo needs: unfinished work never reviewed,
suspended jobs written on GitHub, CI jobs without a machine of GitHub."""

from __future__ import annotations

import datetime as dt
import os
import pathlib
import subprocess
import tempfile
import unittest

from supervisore import ci, lavoro, protocollo, salute, verde
from tests.test_supervisore import REPO, ROOT, T0, Base, cfg

TG = "Matleyx78/tecnigrafo"
# The job that finds no machine in these tests (any hosted job can).
MAC = "Windows (MSVC, Release)"
A, B, C = "a" * 40, "b" * 40, "c" * 40


class IncompletoTest(Base):
    """An attempt that says it has not finished, after publishing commits."""

    def _sessione(self, stato, sha=None, uscita=0):
        def azione(let, lav):
            if sha and (REPO, 20) not in self.gh.issues:
                self.gh.nuova_pr(REPO, 20, 10, sha)
            elif sha:
                self.gh.push(REPO, 20, sha)
            let.uscita = uscita
            let.esito = {"stato": stato, "motivo": "x"} if stato else None
        self.agente.azioni.append(azione)

    def _ev(self, ruolo="esecuzione", giro=0, pr=None, **opz):
        return lavoro.evento(REPO, 10, pr, ruolo, giro, "codex", **opz)

    def test_commit_a_meta_non_va_in_revisione(self) -> None:
        self.gh.controlli(REPO, A, ("test", "completed", "success"),
                          ("Separazione dei riferimenti", "completed", "success"),
                          ("Puntatore del sottomodulo", "completed", "success"))
        self._sessione("incompleto", A)
        self.assertIn("escalation a xhigh", lavoro.esegui(self.amb, self._ev()))
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["opzioni"]["tentativo"]), ("esecuzione", 2))
        self.assertIn("nessun lavoro in attesa", ci.gestisci(self.amb, {"repo": REPO, "sha": A, "pr": 20})[0])
        self._sessione("incompleto", B)
        self.assertIn("fermo", lavoro.esegui(self.amb, ev))
        self.assertIn("ferma", self.gh.etichette_di(REPO, 20))
        self.assertEqual(self.eventi(), [])

    def test_sessione_caduta_dopo_il_push(self) -> None:
        self._sessione(None, A, uscita=1)
        self.assertIn("escalation", lavoro.esegui(self.amb, self._ev()))

    def test_il_secondo_tentativo_trova_tutto_pubblicato(self) -> None:
        self._sessione(None, A, uscita=1)
        lavoro.esegui(self.amb, self._ev())
        [ev] = self.eventi()
        self._sessione("finito")
        self.assertIn("attesa CI", lavoro.esegui(self.amb, ev))

    def test_anche_dopo_ferma_e_riavvia(self) -> None:
        # Without the start of the first attempt every new one would end in
        # «nessun commit nuovo», and `/riavvia` could not help.
        self.gh.nuova_pr(REPO, 20, 10, A)
        self._sessione("incompleto", B)
        lavoro.esegui(self.amb, self._ev("correzioni-ci", 1, 20))
        [ev] = self.eventi()
        self._sessione(None, uscita=1)
        self.assertIn("fermo", lavoro.esegui(self.amb, ev))
        self.gh.togli_etichetta(REPO, 20, "ferma")
        self._sessione("finito")
        out = lavoro.esegui(self.amb, self._ev("correzioni-ci", 1, 20, riavvio=1))
        self.assertIn("attesa CI", out)

    def test_dopo_un_lavoro_finito_servono_commit_nuovi(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, A)
        self._sessione("finito", B)
        self.assertIn("attesa CI", lavoro.esegui(self.amb, self._ev("correzioni-ci", 1, 20)))
        self._sessione("finito")
        out = lavoro.esegui(self.amb, self._ev("correzioni-ci", 1, 20, riavvio=1))
        self.assertIn("escalation", out)


class SospesoTest(Base):
    """A job that cannot start says so in the issue, once."""

    def _ev(self, **opz):
        return lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex", **opz)

    def _pubblica(self, let, lav):
        self.gh.nuova_pr(REPO, 20, 10, A)
        let.esito = {"stato": "finito", "sha": A}

    def test_quota(self) -> None:
        self.amb.stato.sospendi("codex", T0 + dt.timedelta(hours=1), "quota")
        for _ in range(2):
            self.assertIn("sospeso", lavoro.esegui(self.amb, self._ev()))
        [c] = self.gh.comments[(REPO, 10)]
        self.assertIn("codex è sospeso, nessun agente avviato", c["body"])
        self.assertIn("2026-12-20T01:00", c["body"])
        self.assertEqual([(m.stato, m.tentativo) for m in self.marcatori(10)], [("in-coda", 1)])
        self.assertEqual(len(self.amb.stato.in_attesa()), 1)
        # Back from the queue it is still the first attempt.
        self.amb.ora = lambda: T0 + dt.timedelta(hours=2)
        salute.controlla(self.amb, cred=None)
        [ev] = self.eventi()
        self.agente.azioni = [self._pubblica]
        self.assertIn("attesa CI", lavoro.esegui(self.amb, ev))
        self.assertEqual([m.tentativo for m in self.marcatori(10)], [1, 1])

    def test_accesso(self) -> None:
        self.amb.stato.blocca_credenziale("codex", "x", T0)
        lavoro.esegui(self.amb, self._ev())
        [c] = self.gh.comments[(REPO, 10)]
        self.assertIn("accesso di codex da rifare", c["body"])

    def test_disco(self) -> None:
        self.amb.spazio_libero_gb = lambda p: 5.0
        lavoro.esegui(self.amb, self._ev())
        [c] = self.gh.comments[(REPO, 10)]
        self.assertIn("poco spazio su disco", c["body"])

    def test_riavvia_con_l_agente_sospeso(self) -> None:
        # One session only, also when the event of the owner was queued.
        fermo = protocollo.Marcatore(id="10-esecuzione-g0", catena=f"{REPO}#10", ruolo="esecuzione", giro=0,
                                     agente="codex", esecutore="codex", stato="interrotto", tentativo=2)
        self.gh.commento_di(REPO, 10, fermo.testo())
        self.amb.stato.sospendi("codex", T0 + dt.timedelta(hours=1), "quota")
        lavoro.esegui(self.amb, self._ev(riavvio=1))
        self.assertEqual((self.marcatori(10)[-1].stato, self.marcatori(10)[-1].tentativo), ("in-coda", 3))
        self.amb.ora = lambda: T0 + dt.timedelta(hours=2)
        salute.controlla(self.amb, cred=None)
        [ev] = self.eventi()
        self.agente.azioni = [self._pubblica]
        self.assertIn("attesa CI", lavoro.esegui(self.amb, ev))
        self.assertIn("già fatto", lavoro.esegui(self.amb, ev))


class SenzaMacchinaTest(Base):
    """GitHub cancels a job when it finds no machine for it."""

    def setUp(self) -> None:
        super().setUp()
        self.gh.nuova_issue(TG, 10, ["agente:codex", "pacchetto", "media"], "[0.8.3-P1] prova")
        self.gh.nuova_pr(TG, 20, 10, C)
        m = protocollo.Marcatore(id="10-esecuzione-g0", catena=f"{TG}#10", pr=20, ruolo="esecuzione",
                                 giro=0, agente="codex", esecutore="codex", sha=C, stato="attesa-ci")
        self.gh.commento_di(TG, 20, m.testo())

    def _ci(self, tentativo=1, mac="cancelled", runner="", altri="success", stato="completed",
            fine="2026-12-19T23:50:00Z") -> str:
        attesi = self.amb.cfg["repository"][TG]["controlli_attesi"]
        esiti = {n: mac if n == MAC else "skipped" if n.startswith("Cross") else "success" for n in attesi}
        esiti["Verifica"] = altri
        self.gh.controlli(TG, C, *((n, "completed", e) for n, e in esiti.items()))
        self.gh.jobs[77] = [
            {"name": n, "status": stato if n == MAC else "completed", "conclusion": e, "run_attempt": tentativo,
             "runner_name": runner if n == MAC else "GitHub Actions 1", "completed_at": fine}
            for n, e in esiti.items()]
        [out] = ci.gestisci(self.amb, {"repo": TG, "sha": C, "pr": 20})
        return out

    def _commenti(self) -> list:
        return [c["body"] for c in self.gh.comments[(TG, 20)][1:]]

    def test_aspetta_poi_ferma_poi_riprende(self) -> None:
        for k in (1, 2):
            self.assertIn("aspetto il rilancio", self._ci(k))
        self.assertEqual(self._commenti(), [])
        self.assertIn("fermo", self._ci(3))
        self.assertIn("ferma", self.gh.etichette_di(TG, 20))
        [testo] = self._commenti()
        self.assertIn(MAC, testo)
        self.assertIn("Re-run failed jobs", testo)
        self.assertEqual(self.gh.rilanci, [])
        self.assertEqual(self.eventi(), [])
        # Green while the chain is stopped: nothing is lost, nothing starts.
        self.assertIn("tocca al responsabile", self._ci(4, mac="success", runner="GitHub Actions 2"))
        self.assertEqual(self.eventi(), [])
        # `/riavvia`: the wait is still the last transition.
        self.gh.togli_etichetta(TG, 20, "ferma")
        self.assertIn("verde, revisione 1", self._ci(4, mac="success", runner="GitHub Actions 2"))
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["agente"]), ("revisione", "claude"))

    def test_il_repository_non_rilancia(self) -> None:
        self.assertIn("fermo", self._ci(1, fine="2026-12-19T23:29:00Z"))

    def test_gia_ripartita(self) -> None:
        # Started again between the two reads.
        self.assertIn("ripartita", self._ci(2, stato="queued"))
        self.assertEqual(self.gh.rilanci, [])

    def test_guasto_con_la_macchina(self) -> None:
        # The job had a machine: one run again by the supervisor, as before.
        self.assertIn("rilancio d'infrastruttura", self._ci(1, runner="GitHub Actions 3"))
        self.assertEqual(self.gh.rilanci, [77])

    def test_anche_un_errore_vero(self) -> None:
        self.assertIn("correzione 1", self._ci(1, altri="failure"))
        self.assertEqual(self.gh.rilanci, [])


class ConfigurazioneTest(unittest.TestCase):
    CHIAVI = {"controlli_attesi", "controlli_ignorati", "senza_revisione", "preverifica", "ramo_principale",
              "smistamento", "caso_diretto", "rilanci_senza_macchina", "revisione_subito", "sottomodulo"}

    def test_nessuna_chiave_sconosciuta(self) -> None:
        # A misspelt optional key would be ignored in silence.
        for repo, voce in cfg()["repository"].items():
            with self.subTest(repo=repo):
                self.assertLessEqual(set(voce), self.CHIAVI)
                self.assertLessEqual({"controlli_attesi", "preverifica", "ramo_principale"}, set(voce))
                self.assertFalse(set(voce["controlli_attesi"]) & set(voce.get("controlli_ignorati", [])))

    def test_solid_space_come_tecnigrafo(self) -> None:
        repos = cfg()["repository"]
        ss, tg = dict(repos["Matleyx78/solid-space"]), dict(repos[TG])
        attesi = ss.pop("controlli_attesi")
        del tg["controlli_attesi"], tg["sottomodulo"]
        self.assertEqual(ss, tg)
        # Its workflow has a paths filter: absent when only documents change.
        self.assertNotIn("Tecnigrafo core (Linux)", attesi)

    def test_solid_space_verde_con_e_senza_il_core(self) -> None:
        voce = cfg()["repository"]["Matleyx78/solid-space"]

        def esito(**altri) -> str:
            runs = [{"name": n, "id": k, "status": "completed", "conclusion": "success"}
                    for k, n in enumerate(voce["controlli_attesi"])]
            runs += [{"name": n, "id": 90 + k, "status": "completed", "conclusion": e}
                     for k, (n, e) in enumerate(altri.items())]
            return verde.valuta(A, runs, voce["controlli_attesi"], ignorati=voce["controlli_ignorati"]).stato
        self.assertEqual(esito(), "verde")
        self.assertEqual(esito(unisci="failure"), "verde")
        self.assertEqual(esito(**{"Tecnigrafo core (Linux)": "success"}), "verde")
        self.assertEqual(esito(**{"Tecnigrafo core (Linux)": "failure"}), "rossa")


class DecisioneTest(unittest.TestCase):
    def test_agente_scritto_in_maiuscolo(self) -> None:
        testo = (ROOT.parent / ".github" / "workflows" / "decisione.yml").read_text(encoding="utf-8")
        script = testo[testo.index("        run: |") + len("        run: |"):]
        for body, agente in (("@Claude Decisione del responsabile: sì", "claude"),
                             ("@claude Decisione del responsabile: sì", "claude"),
                             ("@Codex Decisione del responsabile: sì", "codex")):
            with self.subTest(body=body), tempfile.TemporaryDirectory() as tmp:
                (pathlib.Path(tmp) / "scripts").mkdir()
                (pathlib.Path(tmp) / "scripts" / "dispatch.sh").write_text('echo "$5"\n')
                res = subprocess.run(["bash", "-c", script], cwd=tmp, capture_output=True, text=True,
                                     env=dict(os.environ, BODY=body, ISSUE="1", COMMENTO="2"))
                self.assertEqual(res.stdout.strip(), agente, res.stderr)


if __name__ == "__main__":
    unittest.main()
