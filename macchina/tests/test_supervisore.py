"""Tests of the supervisor with an in-memory GitHub and fake agents.

Run from macchina/: python3 -m unittest discover -s tests -t .
"""

from __future__ import annotations

import datetime as dt
import json
import pathlib
import re
import tempfile
import unittest
import urllib.error

from supervisore import agenti, catena, ci, configurazione, guasti, lavoro, pausa, protocollo, salute, stato, verde
from supervisore.github import ErroreGitHub, con_ripetizioni
from tests.finto_github import FintoGitHub

REPO = "Matleyx78/prova-orchestratore"
ROOT = pathlib.Path(__file__).resolve().parent.parent
T0 = dt.datetime(2026, 12, 20, 0, 0, tzinfo=dt.timezone.utc)


def cfg() -> dict:
    data = configurazione.carica(ROOT / "macchina.toml", locale=pathlib.Path("/nonexistent"))
    return data


class Agente:
    """A fake CLI session: does what the test says on the fake GitHub."""

    def __init__(self, gh: FintoGitHub):
        self.gh = gh
        self.azioni = []  # callables, one per session, in order
        self.lavori = []

    def __call__(self, lav: agenti.Lavoro, token: str, log=None) -> agenti.Lettura:
        self.lavori.append(lav)
        let = agenti.Lettura(agente=lav.agente, richiesto=lav.scelta)
        let.modello_init = lav.scelta.modello
        let.modelli_visti = {lav.scelta.modello}
        let.impegni_registro = {lav.scelta.impegno}
        let.registro_letto = True
        let.uscita = 0
        action = self.azioni.pop(0)
        action(let, lav)
        return let


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        tmp = pathlib.Path(self.tmp.name)
        self.gh = FintoGitHub()
        self.agente = Agente(self.gh)
        self.notifiche = []
        c = cfg()
        c["percorsi"]["catene"] = str(tmp / "catene")
        self.amb = lavoro.Ambiente(
            gh=self.gh, cfg=c, modelli=configurazione.Modelli.da_file(ROOT / "modelli.toml"),
            stato=stato.Stato(tmp / "stato", tmp / "blocchi"), avvia=self.agente,
            token_agenti=lambda a: "tok", notifica=lambda t, x: self.notifiche.append((t, x)),
            ora=lambda: T0, spazio_libero_gb=lambda p: 100.0)
        self.gh.nuova_issue(REPO, 10, ["agente:codex", "pacchetto", "media"], "[P20] prova")
        guasti._FIRED.clear()

    def eventi(self) -> list[dict]:
        out = [e for _, t, e in self.gh.eventi if t == "lavoro"]
        self.gh.eventi.clear()
        return out

    def marcatori(self, n: int) -> list[protocollo.Marcatore]:
        return protocollo.dai_commenti(self.gh.comments.get((REPO, n), []), "Matleyx78")


class ProtocolloTest(unittest.TestCase):
    def test_roundtrip(self) -> None:
        m = protocollo.Marcatore(id="10-esecuzione-g0", catena=f"{REPO}#10", ruolo="esecuzione",
                                 giro=0, agente="codex", esecutore="codex", stato="avviato", pr=20,
                                 sha="abc1234")
        self.assertEqual(protocollo.leggi("testo\n" + m.testo()), [m])

    def test_altre_versioni_ignorate_e_v1_rotto_rifiutato(self) -> None:
        self.assertEqual(protocollo.leggi("<!-- catena v2: id=x -->"), [])
        with self.assertRaises(protocollo.ErroreProtocollo):
            protocollo.leggi("<!-- catena v1: id=x catena=a/b#1 -->")

    def test_e_nuovo(self) -> None:
        m = protocollo.Marcatore(id="a", catena="a/b#1", ruolo="revisione", giro=1, agente="claude",
                                 esecutore="codex", stato="avviato")
        self.assertTrue(protocollo.e_nuovo(None, m))
        self.assertFalse(protocollo.e_nuovo(m, m))
        self.assertTrue(protocollo.e_nuovo(m, m.con(stato="concluso")))
        self.assertFalse(protocollo.e_nuovo(m.con(stato="concluso"), m))
        self.assertTrue(protocollo.e_nuovo(m.con(stato="concluso"), m.con(tentativo=2)))

    def test_autore(self) -> None:
        m = protocollo.Marcatore(id="a", catena="a/b#1", ruolo="revisione", giro=1, agente="claude",
                                 esecutore="codex", stato="avviato")
        comments = [{"body": m.testo(), "user": {"login": "altro"}}]
        self.assertEqual(protocollo.dai_commenti(comments, "Matleyx78"), [])


class VerdeTest(unittest.TestCase):
    def run_(self, name, status="completed", concl="success", id_=1):
        return {"id": id_, "name": name, "status": status, "conclusion": concl}

    def test_nessun_controllo_non_e_verde(self) -> None:
        self.assertEqual(verde.valuta("a", [], ["test"]).stato, "mancante")

    def test_ultimo_tentativo(self) -> None:
        runs = [self.run_("test", concl="failure", id_=1), self.run_("test", id_=2)]
        self.assertEqual(verde.valuta("a", runs, ["test"]).stato, "verde")

    def test_mancante_e_in_corso(self) -> None:
        self.assertEqual(verde.valuta("a", [self.run_("test")], ["test", "sep"]).stato, "mancante")
        self.assertEqual(verde.valuta("a", [self.run_("test", "in_progress", None)], ["test"]).stato, "in-corso")

    def test_controlli_ignorati(self) -> None:
        # Tecnigrafo: the merge command leaves its job on the head commit, red
        # after a refusal and running while it waits.
        test = self.run_("test")
        for run in (self.run_("unisci", concl="failure"), self.run_("unisci", "in_progress", None)):
            self.assertNotEqual(verde.valuta("a", [test, run], ["test"]).stato, "verde")
            self.assertEqual(verde.valuta("a", [test, run], ["test"], ignorati=["unisci"]).stato, "verde")
        self.assertEqual(verde.valuta("a", [self.run_("unisci")], [], ignorati=["unisci"]).stato, "mancante")

    def test_infrastruttura(self) -> None:
        res = verde.valuta("a", [self.run_("test", concl="cancelled")], ["test"])
        self.assertTrue(res.infrastruttura)
        res = verde.valuta("a", [self.run_("test", concl="failure")], ["test"], ["AssertionError"])
        self.assertFalse(res.infrastruttura)


class LetturaTest(unittest.TestCase):
    def test_claude(self) -> None:
        scelta = configurazione.Scelta("claude-opus-5-5", "high", "t")
        lines = [
            json.dumps({"type": "macchina.versione", "versione": "Claude Code 2.1.353"}),
            json.dumps({"type": "system", "subtype": "init", "model": "claude-opus-5-5",
                        "permissionMode": "dontAsk", "session_id": "s1"}),
            json.dumps({"type": "assistant", "message": {"model": "claude-opus-5-5"}}),
            json.dumps({"type": "result", "is_error": False, "structured_output": {"stato": "finito"},
                        "usage": {"input_tokens": 10, "output_tokens": 5}}),
            json.dumps({"type": "macchina.registro", "letto": True, "modelli": ["claude-opus-5-5"],
                        "impegni": ["high"], "sessione": "s1"}),
        ]
        let = agenti.Lettura("claude", scelta).leggi_righe(lines)
        self.assertEqual(let.esito, {"stato": "finito"})
        self.assertTrue(let.modello_ok())
        self.assertTrue(let.impegno_ok())
        self.assertIn("Claude Code 2.1.353", let.riga_modello())

    def test_codex_modello_diverso_e_quota(self) -> None:
        scelta = configurazione.Scelta("gpt-6.1-sol", "high", "t")
        lines = [
            json.dumps({"type": "thread.started", "thread_id": "th"}),
            json.dumps({"type": "item.completed", "item": {"type": "agent_message",
                                                           "text": '{"stato": "incompleto"}'}}),
            json.dumps({"type": "turn.failed", "error": {"message": "You've hit your usage limit. Try again at 5:00 PM."}}),
            json.dumps({"type": "macchina.registro", "letto": True, "modelli": ["gpt-5.6-sol"], "impegni": ["high"]}),
        ]
        let = agenti.Lettura("codex", scelta).leggi_righe(lines)
        self.assertFalse(let.modello_ok())
        self.assertTrue(let.quota)
        self.assertEqual(let.sessione, "th")
        self.assertEqual(let.esito, {"stato": "incompleto"})

    def test_registro_non_letto(self) -> None:
        let = agenti.Lettura("codex", configurazione.Scelta("gpt-6.1-sol", "high", "t"))
        self.assertIsNone(let.modello_ok())
        self.assertIsNone(let.impegno_ok())


REVISIONE_PULITA = """Revisione di claude

Giro di revisione: 1

Modello e impegno: claude-opus-5-5, impegno high.

**Che cosa ho controllato**

- File toccati: solo `src/roman.py` e `tests/test_roman.py`.
- In locale i test passano: 19 test, 5 saltati.

**Segnalazioni**

1. [facoltativa] `src/roman.py`: la tabella `symbols` viene ricreata a ogni chiamata.

**Esito**: nessuna [bloccante] e nessuna [decisione]. Metto l'etichetta `pronta`.
"""


class ClassiTest(unittest.TestCase):
    """Only a line that starts with its class is a finding (AGENTS.md)."""

    def test_classi_nominate_nel_testo_non_contano(self) -> None:
        # The review of PR #99 stopped its chain: «nessuna [bloccante] e
        # nessuna [decisione]» was read as one blocker and one decision.
        self.assertEqual(catena.conta_classi(REVISIONE_PULITA),
                         {"bloccante": 0, "decisione": 0, "facoltativa": 1})
        testo = ("Non ci sono segnalazioni [bloccante].\nLa [bloccante] del giro 1 è chiusa.\n"
                 "Ci sono [decisione] aperte? No.")
        self.assertEqual(catena.conta_classi(testo),
                         {"bloccante": 0, "decisione": 0, "facoltativa": 0})

    def test_forme_delle_segnalazioni(self) -> None:
        testo = "\n".join([
            "[bloccante] manca un test",
            "- **[bloccante]** il caso 0 non è gestito",
            "  * [Decisione] serve una scelta",
            "2) [facoltativa] un nome migliore",
            "### [decisione] limite superiore",
            "__[facoltativa]__ un commento",
        ])
        self.assertEqual(catena.conta_classi(testo),
                         {"bloccante": 2, "decisione": 2, "facoltativa": 2})
        self.assertEqual(catena.conta_classi(""), {"bloccante": 0, "decisione": 0, "facoltativa": 0})


class ModelliTest(unittest.TestCase):
    def setUp(self) -> None:
        self.m = configurazione.Modelli.da_file(ROOT / "modelli.toml")

    def test_scelte(self) -> None:
        self.assertEqual(self.m.scegli("codex", "esecuzione", "media").impegno, "high")
        self.assertEqual(self.m.scegli("claude", "revisione", None).impegno, "high")
        self.assertEqual(self.m.scegli("codex", "correzioni-ci", None).modello, "gpt-6.2-sol")

    def test_fascia_della_issue(self) -> None:
        riga = "**Difficoltà:** media · **Modello:** medio · **Impegno:** "
        for testo, fascia in ((riga + "alto", "forte"), (riga + "basso", "leggera"),
                              (riga + "medio", "media"), (riga + "molto alto", "forte"),
                              (riga + "da decidere", "media"), ("", "media")):
            with self.subTest(testo=testo):
                self.assertEqual(self.m.fascia_della_issue({"media", "pacchetto"}, testo), fascia)
        self.assertIsNone(self.m.fascia_della_issue({"pacchetto"}, ""))

    def test_rifiuti(self) -> None:
        with self.assertRaises(configurazione.ErroreConfigurazione):
            self.m.scegli("codex", "esecuzione", None)
        with self.assertRaises(configurazione.ErroreConfigurazione):
            self.m.scegli("codex", "esecuzione", "media", configurazione.Scelta("", "low", "x"))
        with self.assertRaises(configurazione.ErroreConfigurazione):
            self.m.scegli("claude", "esecuzione", "media", configurazione.Scelta("opus", "", "x"))

    def test_escalation(self) -> None:
        self.assertEqual(self.m.un_gradino_sopra("codex", "high"), "xhigh")
        self.assertIsNone(self.m.un_gradino_sopra("codex", "xhigh"))
        self.assertEqual(self.m.un_gradino_sopra("claude", "medium"), "high")


class RipristinoTest(unittest.TestCase):
    def test_ore(self) -> None:
        self.assertEqual(stato.ora_di_ripristino("Try again at 5:00 PM", T0).hour, 17)
        self.assertEqual(stato.ora_di_ripristino("resets in 2 hours", T0), T0 + dt.timedelta(hours=2, minutes=5))
        self.assertEqual(stato.ora_di_ripristino("boh", T0), T0 + dt.timedelta(hours=1))


class RipetizioniTest(unittest.TestCase):
    def setUp(self) -> None:
        self.t = T0
        self.pause = []

    def ora(self) -> dt.datetime:
        return self.t

    def dormi(self, s: float) -> None:
        self.pause.append(s)
        self.t += dt.timedelta(seconds=s)

    def fallisce(self, *errori):
        errori = list(errori)

        def fn():
            if errori:
                raise errori.pop(0)
            return "ok"
        return fn

    def test_rete_e_5xx_ripetuti(self) -> None:
        fn = self.fallisce(urllib.error.URLError("timed out"), TimeoutError(),
                           ErroreGitHub(502, "bad gateway", "/x"), ErroreGitHub(429, "slow down", "/x"))
        self.assertEqual(con_ripetizioni(fn, 15, self.ora, self.dormi), "ok")
        self.assertEqual(self.pause, [60.0] * 4)

    def test_4xx_non_ripetuto(self) -> None:
        with self.assertRaises(ErroreGitHub):
            con_ripetizioni(self.fallisce(ErroreGitHub(404, "not found", "/x")), 15, self.ora, self.dormi)
        self.assertEqual(self.pause, [])

    def test_limite_orario_aspettato(self) -> None:
        # 01/01/2027, tecnigrafo#1443: the session had published, and the job
        # crashed on the first read after it.
        limite = ErroreGitHub(403, "API rate limit exceeded for user ID 1", "/x")
        self.assertEqual(con_ripetizioni(self.fallisce(*[limite] * 40), 15, self.ora, self.dormi), "ok")
        self.assertEqual(sum(self.pause), 40 * 60)

    def test_limite_orario_al_massimo_un_ora(self) -> None:
        fn = self.fallisce(*[ErroreGitHub(403, "API rate limit exceeded", "/x")] * 100)
        with self.assertRaises(ErroreGitHub):
            con_ripetizioni(fn, 15, self.ora, self.dormi)
        self.assertEqual(sum(self.pause), 60 * 60)

    def test_403_dei_permessi_non_ripetuto(self) -> None:
        fn = self.fallisce(ErroreGitHub(403, "Resource not accessible by personal access token", "/x"))
        with self.assertRaises(ErroreGitHub):
            con_ripetizioni(fn, 15, self.ora, self.dormi)
        self.assertEqual(self.pause, [])

    def test_si_arrende_dopo_i_minuti(self) -> None:
        fn = self.fallisce(*[urllib.error.URLError("timed out")] * 100)
        with self.assertRaises(urllib.error.URLError):
            con_ripetizioni(fn, 15, self.ora, self.dormi)
        self.assertEqual(sum(self.pause), 15 * 60)


class LimitiTest(unittest.TestCase):
    def test_ruolo_piu_lungo_e_attesa_di_github_sotto_il_job(self) -> None:
        # The job of lavoro.yml must outlive the agent and the wait for GitHub
        # after it, or a slow GitHub turns into a job killed by the runner.
        limiti = cfg()["limiti"]
        yml = (ROOT / "workflows" / "lavoro.yml").read_text(encoding="utf-8")
        job = int(re.search(r"timeout-minutes:\s*(\d+)", yml).group(1))
        self.assertLess(max(limiti["minuti"].values()) + limiti["attesa_github_minuti"], job)


class CodaTest(unittest.TestCase):
    def test_la_coda_aspetta_il_blocco(self) -> None:
        # A job and the salute timer write the queue at the same time: the
        # second waits for the first, so no job is lost in between.
        import threading
        with tempfile.TemporaryDirectory() as tmp:
            st = stato.Stato(pathlib.Path(tmp) / "stato", pathlib.Path(tmp) / "blocchi")
            st.metti_in_attesa({"issue": 1}, "quota")
            with st.blocco("in-attesa"):
                t = threading.Thread(target=st.metti_in_attesa, args=({"issue": 2}, "quota"))
                t.start()
                t.join(0.3)
                self.assertTrue(t.is_alive())
                self.assertEqual(len(st.in_attesa()), 1)
            t.join(5)
            self.assertFalse(t.is_alive())
            self.assertEqual(st.prendi_in_attesa(lambda ev: ev["issue"] == 1), [{"issue": 1}])
            self.assertEqual([e["evento"] for e in st.in_attesa()], [{"issue": 2}])


class PostiTest(unittest.TestCase):
    """R7: limiti.codex_sessioni places for the Codex sessions."""

    def _stato(self, tmp: str) -> stato.Stato:
        return stato.Stato(pathlib.Path(tmp) / "stato", pathlib.Path(tmp) / "blocchi")

    def test_due_posti_due_insieme_il_terzo_aspetta(self) -> None:
        import threading
        with tempfile.TemporaryDirectory() as tmp:
            st, presi = self._stato(tmp), []

            def terzo() -> None:
                with st.posto("codex", 2, pausa=0.05) as numero:
                    presi.append(numero)

            with st.posto("codex", 2) as primo:
                with st.posto("codex", 2) as secondo:
                    self.assertEqual((primo, secondo), (1, 2))
                    t = threading.Thread(target=terzo)
                    t.start()
                    t.join(0.3)
                    self.assertTrue(t.is_alive())
                t.join(5)
                self.assertFalse(t.is_alive())
            self.assertEqual(presi, [2])

    def test_un_posto_e_il_blocco_di_prima(self) -> None:
        # One place is the lock "codex" itself: a job started by the version
        # before still excludes the new one, and the other way round.
        with tempfile.TemporaryDirectory() as tmp:
            st = self._stato(tmp)
            with st.posto("codex", 1) as numero:
                self.assertEqual(numero, 1)
                with st.blocco("codex", attendi=False) as libero:
                    self.assertFalse(libero)
            with st.blocco("codex", attendi=False) as libero:
                self.assertTrue(libero)

    def test_zero_o_negativo_vale_uno(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            st = self._stato(tmp)
            with st.posto("codex", 0) as numero:
                self.assertEqual(numero, 1)
                with st.blocco("codex-2", attendi=False) as libero:
                    self.assertTrue(libero)

    def test_il_limite_della_configurazione(self) -> None:
        self.assertEqual(cfg()["limiti"]["codex_sessioni"], 2)


class PausaTest(unittest.TestCase):
    """The owner's switch: supervisore pausa on|off|stato."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        tmp = pathlib.Path(self.tmp.name)
        self.st = stato.Stato(tmp / "stato", tmp / "blocchi")
        self.job = 0

    def _comando(self, argomenti: list[str], ora: dt.datetime) -> tuple[int, list[str], bool]:
        return pausa.comando(self.st, argomenti, ora, runner=lambda: self.job)

    def test_on_stato_off(self) -> None:
        self.assertEqual(self._comando(["stato"], T0)[1][0], "macchina non in pausa")
        codice, righe, riparti = self._comando(["on", "installo", "la", "#199"], T0)
        self.assertEqual((codice, riparti), (0, False))
        self.assertEqual(self.st.pausa()["motivo"], "installo la #199")
        self.assertIn("IN PAUSA", righe[0])
        self.assertIn("si può installare: sì", righe)
        # A second "on" keeps the first time and reason.
        self._comando(["on", "altro"], T0 + dt.timedelta(hours=1))
        self.assertEqual(self.st.pausa(), {"da": T0.isoformat(timespec="seconds"), "motivo": "installo la #199"})
        codice, righe, riparti = self._comando(["off"], T0)
        self.assertEqual((codice, riparti), (0, False))
        self.assertIsNone(self.st.pausa())
        self.assertEqual(self._comando(["off"], T0)[1], ["la macchina non era in pausa"])

    def test_off_con_la_coda_fa_ripartire(self) -> None:
        self.st.metti_in_pausa(T0)
        self.st.metti_in_attesa({"issue": 1}, "la pausa della macchina")
        codice, righe, riparti = self._comando(["off"], T0)
        self.assertTrue(riparti)
        self.assertIn("1 lavori in coda", righe[0])

    def test_un_lavoro_in_corso_si_vede(self) -> None:
        self.st.metti_in_pausa(T0)
        with self.st.blocco("catena-Matleyx78_prova-10"):
            righe = self._comando([], T0)[1]
            self.assertIn("lavori in corso: 1 (Matleyx78_prova-10)", righe)
            self.assertIn("si può installare: no, aspetta la fine dei lavori in corso", righe)
        # The lock file stays after the job: free again, it does not count.
        self.assertIn("lavori in corso: 0", self._comando(["stato"], T0)[1])
        self.assertEqual(self.st.blocchi_presi(), [])

    def test_un_job_sui_runner_o_salute_fermano_l_installazione(self) -> None:
        # A job before the lock of its chain, or a «CI finita»: only the
        # processes of the runners show it.
        self.st.metti_in_pausa(T0)
        self.job = 1
        righe = self._comando(["stato"], T0)[1]
        self.assertIn("job sui runner: 1", righe)
        self.assertIn("si può installare: no, aspetta la fine dei lavori in corso", righe)
        self.job = 0
        with self.st.blocco("salute"):
            righe = self._comando(["stato"], T0)[1]
            self.assertIn("job sui runner: 0; «Salute» in corso", righe)
            self.assertNotIn("si può installare: sì", righe)
        self.assertIn("si può installare: sì", self._comando(["stato"], T0)[1])

    def test_i_processi_dei_runner_si_contano(self) -> None:
        self.assertIsInstance(pausa.runner_al_lavoro(), int)

    def test_comando_sconosciuto(self) -> None:
        self.assertEqual(self._comando(["forse"], T0)[0], 2)
        self.assertIsNone(self.st.pausa())


class CatenaTest(Base):
    """A whole chain: execution, CI, review with blockers, corrections, ready."""

    def test_catena_completa(self) -> None:
        gh = self.gh

        def esegue(let, lav):
            self.assertEqual(lav.scelta.impegno, "high")
            gh.nuova_pr(REPO, 20, 10, "a" * 40)
            let.esito = {"stato": "finito", "pr": 20, "sha": "a" * 40}

        def rivede(bloccanti):
            def action(let, lav):
                body = "Revisione di Claude\n\nGiro di revisione: %d\n\n" % (len(self.agente.lavori) // 2)
                body += "\n".join(["[bloccante] x"] * bloccanti + ["[facoltativa] y"])
                gh.commento_di(REPO, 20, body)
                let.esito = {"stato": "finito", "bloccanti": bloccanti}
            return action

        def corregge(let, lav):
            gh.push(REPO, 20, "b" * 40)
            let.esito = {"stato": "finito", "pr": 20, "sha": "b" * 40}

        self.agente.azioni = [esegue, rivede(2), corregge, rivede(0)]

        # 1. execution; the CI is still running when the agent ends.
        gh.controlli(REPO, "a" * 40, ("test", "in_progress", None))
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("attesa CI", out)
        self.assertEqual(self.marcatori(20)[-1].stato, "attesa-ci")
        self.assertEqual(self.eventi(), [])

        # The same event again does nothing (idempotent).
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("già fatto", out)

        # 2. CI green → review round 1 to Claude.
        gh.controlli(REPO, "a" * 40, ("test", "completed", "success"),
                     ("Separazione dei riferimenti", "completed", "success"),
                     ("Puntatore del sottomodulo", "completed", "success"))
        ci.gestisci(self.amb, {"repo": REPO, "sha": "a" * 40, "pr": 20})
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"]), ("revisione", 1, "claude"))

        # 3. review with two blockers → corrections round 1 to Codex.
        lavoro.esegui(self.amb, ev)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"]), ("correzioni", 1, "codex"))

        # 4. corrections; CI already green when the agent ends → review 2 at once.
        gh.controlli(REPO, "b" * 40, ("test", "completed", "success"),
                     ("Separazione dei riferimenti", "completed", "success"),
                     ("Puntatore del sottomodulo", "completed", "success"))
        lavoro.esegui(self.amb, ev)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"]), ("revisione", 2))

        # 5. review without blockers → pronta.
        out = lavoro.esegui(self.amb, ev)
        self.assertIn("pronta", out)
        self.assertIn("pronta", gh.etichette_di(REPO, 20))
        self.assertEqual(self.eventi(), [])
        ids = [m.id for m in self.marcatori(20) if m.stato == "concluso"]
        self.assertIn("10-revisione-g2", ids)

    def _verde(self, sha: str) -> None:
        self.gh.controlli(REPO, sha, ("test", "completed", "success"),
                          ("Separazione dei riferimenti", "completed", "success"),
                          ("Puntatore del sottomodulo", "completed", "success"))

    def _riferimenti(self) -> None:
        """A chain of references whose execution waits for the CI of a…"""
        rcfg = dict(self.amb.cfg["repository"][REPO], senza_revisione=["riferimenti"])
        self.amb.cfg["repository"] = dict(self.amb.cfg["repository"], **{REPO: rcfg})
        self.gh.nuova_issue(REPO, 10, ["agente:claude", "riferimenti", "media"], "[R20] prova")

        def esegue(let, lav):
            self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
            let.esito = {"stato": "finito", "pr": 20, "sha": "a" * 40}
        self.agente.azioni = [esegue]
        self.gh.controlli(REPO, "a" * 40, ("test", "in_progress", None))
        lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "claude"))

    def test_riferimenti_pronti_senza_revisione(self) -> None:
        self._riferimenti()
        # The row "riferimenti" of modelli.toml, not the band of the issue.
        self.assertEqual(self.agente.lavori[0].scelta.origine, "ruolo riferimenti")
        ev = {"repo": REPO, "sha": "a" * 40, "pr": 20}
        ci.gestisci(self.amb, ev)
        self.assertNotIn("pronta", self.gh.etichette_di(REPO, 20))  # still running
        self._verde("a" * 40)
        self.assertIn("pronta senza revisione", ci.gestisci(self.amb, ev)[0])
        self.assertIn("pronta", self.gh.etichette_di(REPO, 20))
        self.assertEqual(self.marcatori(20)[-1].stato, "concluso")
        self.assertEqual(self.eventi(), [])
        n = len(self.gh.comments[(REPO, 20)])
        self.assertIn("nessun lavoro in attesa", ci.gestisci(self.amb, ev)[0])
        self.assertEqual(len(self.gh.comments[(REPO, 20)]), n)

    def test_riferimenti_rossi_o_fermi_non_sono_pronti(self) -> None:
        self._riferimenti()
        ev = {"repo": REPO, "sha": "a" * 40, "pr": 20}
        self._verde("a" * 40)
        self.gh.aggiungi_etichetta(REPO, 10, "decisione")
        self.assertIn("aspetta il responsabile", ci.gestisci(self.amb, ev)[0])
        self.gh.togli_etichetta(REPO, 10, "decisione")
        self.gh.controlli(REPO, "a" * 40, ("test", "completed", "failure"),
                          ("Separazione dei riferimenti", "completed", "success"),
                          ("Puntatore del sottomodulo", "completed", "success"))
        ci.gestisci(self.amb, ev)
        self.assertNotIn("pronta", self.gh.etichette_di(REPO, 20))
        [nxt] = self.eventi()
        self.assertEqual((nxt["ruolo"], nxt["agente"]), ("correzioni-ci", "claude"))

    def test_senza_configurazione_i_riferimenti_si_rivedono(self) -> None:
        self._riferimenti()
        del self.amb.cfg["repository"][REPO]["senza_revisione"]
        self._verde("a" * 40)
        ci.gestisci(self.amb, {"repo": REPO, "sha": "a" * 40, "pr": 20})
        [nxt] = self.eventi()
        self.assertEqual((nxt["ruolo"], nxt["agente"]), ("revisione", "codex"))

    def test_correzioni_senza_commit_tornano_in_revisione(self) -> None:
        # F3, night 1 (#87): the only blocker was the title of the pull
        # request, fixed without a commit. Before, the machine called it
        # «incompleto», escalated and ended in a decision.
        gh = self.gh
        gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self._verde("a" * 40)
        gh.commento_di(REPO, 20, "Revisione di Claude\n\nGiro di revisione: 1\n\n[bloccante] titolo in inglese")

        def titolo(let, lav):
            gh.commento_di(REPO, 20, "Correzioni del giro 1: titolo tradotto, nessun commit.")
            let.esito = {"stato": "finito", "pr": 20, "sha": "a" * 40}
        self.agente.azioni = [titolo]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, 20, "correzioni", 1, "codex", "a" * 40))
        self.assertIn("attesa CI", out)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"], ev["sha"]),
                         ("revisione", 2, "claude", "a" * 40))
        self.assertTrue(any("senza commit nuovo" in c["body"] for c in gh.comments[(REPO, 20)]))

    def test_senza_commit_e_non_finito_resta_incompleto(self) -> None:
        gh = self.gh
        gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self._verde("a" * 40)
        gh.commento_di(REPO, 20, "Revisione di Claude\n\nGiro di revisione: 1\n\n[bloccante] x")

        def niente(let, lav):
            let.esito = {"stato": "incompleto", "motivo": "test rossi"}
        self.agente.azioni = [niente]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, 20, "correzioni", 1, "codex", "a" * 40))
        self.assertIn("escalation a xhigh", out)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["opzioni"]["impegno"]), ("correzioni", "xhigh"))

    def test_ripresa_senza_commit_torna_in_revisione(self) -> None:
        # solid-space#548: the decision changed only the «Dipende da» lines of
        # three issues. Before, the machine called it «incompleto» and tried
        # again with a higher effort, to the same end.
        gh = self.gh
        gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self._verde("a" * 40)
        gh.commento_di(REPO, 20, "Revisione di Claude\n\nGiro di revisione: 1\n\n[bloccante] righe delle issue")

        def righe(let, lav):
            gh.commento_di(REPO, 20, "Decisione applicata alle issue, nessun commit.")
            let.esito = {"stato": "finito", "pr": 20, "sha": "a" * 40}
        self.agente.azioni = [righe]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "ripresa", 0, "codex", id="10-ripresa-7"))
        self.assertIn("attesa CI", out)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"], ev["sha"]),
                         ("revisione", 2, "claude", "a" * 40))

    def test_ripresa_senza_commit_e_non_finita_resta_incompleta(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
        self._verde("a" * 40)

        def niente(let, lav):
            let.esito = {"stato": "incompleto", "motivo": "test rossi"}
        self.agente.azioni = [niente]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "ripresa", 0, "codex", id="10-ripresa-7"))
        self.assertIn("escalation a xhigh", out)

    def test_ripresa_del_revisore_con_bloccante(self) -> None:
        # The resume comes with round 0 (decisione.yml) and round 1 already
        # had its corrections: the new ones are about round 1, under an id
        # of their own, so they are not taken for «già fatto».
        gh = self.gh
        gh.nuova_pr(REPO, 20, 10, "a" * 40)
        gh.commento_di(REPO, 20, "Revisione di Claude\n\nGiro di revisione: 1\n\n[bloccante] x")
        fatte = protocollo.Marcatore(id=protocollo.id_lavoro(10, "correzioni", 1), catena=f"{REPO}#10",
                                     pr=20, ruolo="correzioni", giro=1, agente="codex",
                                     esecutore="codex", sha="a" * 40, stato="concluso")
        gh.commento_di(REPO, 20, fatte.testo())
        gh.aggiungi_etichetta(REPO, 10, "decisione")
        gh.aggiungi_etichetta(REPO, 20, "decisione")

        def riprende(let, lav):
            gh.togli_etichetta(REPO, 10, "decisione")
            gh.togli_etichetta(REPO, 20, "decisione")
            gh.commento_di(REPO, 20, "Ripresa dopo la decisione (giro 1)\n\n[bloccante] applica la regola decisa")
            let.esito = {"stato": "finito"}

        def corregge(let, lav):
            gh.push(REPO, 20, "b" * 40)
            let.esito = {"stato": "finito", "pr": 20, "sha": "b" * 40}
        self.agente.azioni = [riprende, corregge]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "ripresa", 0, "claude", id="10-ripresa-555"))
        self.assertIn("correzioni dopo la ripresa", out)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["agente"]), ("correzioni", 1, "codex"))
        self.assertEqual(ev["opzioni"]["id"], "10-ripresa-555-correzioni")
        self._verde("b" * 40)
        out = lavoro.esegui(self.amb, ev)
        self.assertIn("attesa CI", out)
        self.assertIn("giro di revisione 1", self.agente.lavori[-1].prompt)
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["sha"]), ("revisione", 2, "b" * 40))

    def test_revisione_pulita_che_nomina_le_classi(self) -> None:
        gh = self.gh
        gh.nuova_pr(REPO, 20, 10, "a" * 40)

        def rivede(let, lav):
            gh.commento_di(REPO, 20, REVISIONE_PULITA)
            let.esito = {"stato": "finito"}
        self.agente.azioni = [rivede]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, 20, "revisione", 1, "claude"))
        self.assertIn("pronta", out)
        self.assertIn("pronta", gh.etichette_di(REPO, 20))
        self.assertNotIn("decisione", gh.etichette_di(REPO, 20))
        self.assertNotIn("decisione", gh.etichette_di(REPO, 10))
        self.assertEqual(self.eventi(), [])

    def test_push_durante_la_revisione(self) -> None:
        gh = self.gh
        gh.nuova_pr(REPO, 20, 10, "a" * 40)

        def rivede_mentre_arriva_un_push(let, lav):
            gh.commento_di(REPO, 20, "Revisione di Claude\n\nGiro di revisione: 1\n\n[facoltativa] y")
            gh.push(REPO, 20, "b" * 40)
            let.esito = {"stato": "finito"}
        self.agente.azioni = [rivede_mentre_arriva_un_push]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, 20, "revisione", 1, "claude"))
        self.assertIn("giro 2", out)
        self.assertNotIn("pronta", gh.etichette_di(REPO, 20))
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"], ev["sha"]), ("revisione", 2, "b" * 40))

    def test_modello_diverso_ferma(self) -> None:
        def sbaglia(let, lav):
            let.modelli_visti = {"gpt-5.6-sol"}
        self.agente.azioni = [sbaglia]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("modello diverso", out)
        self.assertIn("ferma", self.gh.etichette_di(REPO, 10))

    def test_modello_non_verificato(self) -> None:
        shas = iter(["c" * 40, "9" * 40])

        def senza_registro(let, lav):
            let.impegni_registro = set()
            let.esito = {"stato": "finito"}
            sha = next(shas)
            if (REPO, 20) in self.gh.issues:
                self.gh.push(REPO, 20, sha)
            else:
                self.gh.nuova_pr(REPO, 20, 10, sha)
        self.agente.azioni = [senza_registro]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("non verificato", out)
        # With "avvisa" the same session goes on.
        self.amb.cfg["modello_non_verificato"] = "avvisa"
        self.gh.togli_etichetta(REPO, 10, "ferma")
        self.agente.azioni = [senza_registro]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex", riavvio=1))
        self.assertIn("attesa CI", out)

    def test_tempo_scaduto_continua_poi_ferma(self) -> None:
        """At the limit the session log is gone: not a wrong model, the work goes on."""
        def scade(let, lav):
            let.scaduto, let.uscita = True, 1
            let.registro_letto, let.impegni_registro = False, set()
        self.agente.azioni = [scade] * 4
        ev = lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex", riavvio=1)
        for n in (1, 2):
            self.assertIn("continua", lavoro.esegui(self.amb, ev))
            [ev] = self.eventi()
            self.assertEqual(ev["opzioni"], {"prosegue": n, "tentativo": n + 1})
        self.assertNotIn("ferma", self.gh.etichette_di(REPO, 10))
        self.assertIn("tempo scaduto (150 minuti)", lavoro.esegui(self.amb, ev))
        self.assertIn("ferma", self.gh.etichette_di(REPO, 10))
        self.assertEqual(self.eventi(), [])
        # Same effort every time, and only the first run starts from a clean clone.
        self.assertEqual(len({lav.scelta.impegno for lav in self.agente.lavori}), 1)
        self.assertEqual([lav.riprendi for lav in self.agente.lavori], [False, True, True])
        self.assertIn("150 minuti", self.agente.lavori[0].prompt)
        # `/riavvia` after the stop goes on from the same files.
        self.gh.togli_etichetta(REPO, 10, "ferma")
        lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex", riavvio=1))
        self.assertTrue(self.agente.lavori[-1].riprendi)

    def test_tempo_scaduto_del_revisore_ferma(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)

        def scade(let, lav):
            let.scaduto, let.uscita, let.impegni_registro = True, 1, set()
        self.agente.azioni = [scade]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, 20, "revisione", 1, "claude", "a" * 40))
        self.assertIn("fermo (tempo scaduto", out)
        self.assertNotIn("Fai commit", self.agente.lavori[-1].prompt)
        self.assertEqual(self.eventi(), [])

    def test_un_altro_lavoro_parte_dal_clone_pulito(self) -> None:
        self.gh.nuova_pr(REPO, 20, 10, "a" * 40)

        def muore(let, lav):
            let.scaduto, let.uscita = True, 1
        self.agente.azioni = [muore, muore]
        lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        lavoro.esegui(self.amb, lavoro.evento(REPO, 10, 20, "correzioni", 1, "codex", "a" * 40))
        self.assertFalse(self.agente.lavori[-1].riprendi)

    def test_incompleto_escalation_poi_ferma(self) -> None:
        def niente(let, lav):
            let.esito = {"stato": "incompleto", "motivo": "test rossi"}
        self.agente.azioni = [niente, niente]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("escalation a xhigh", out)
        [ev] = self.eventi()
        self.assertEqual(ev["opzioni"]["impegno"], "xhigh")
        out = lavoro.esegui(self.amb, ev)
        self.assertIn("fermo", out)
        self.assertEqual(self.agente.lavori[-1].scelta.impegno, "xhigh")
        self.assertIn("ferma", self.gh.etichette_di(REPO, 10))
        self.assertEqual(self.eventi(), [])

    def test_quota_sospende_e_salute_rimanda(self) -> None:
        def quota(let, lav):
            let.quota = True
            let.riavvio_quota = "5:00 PM"
        self.agente.azioni = [quota]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("quota", out)
        self.assertEqual(self.marcatori(10)[-1].stato, "in-coda")
        # Before the reset nothing starts.
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex", tentativo=2))
        self.assertIn("sospeso", out)
        # After the reset salute sends the job again.
        self.amb.ora = lambda: T0 + dt.timedelta(hours=18)
        rep = salute.controlla(self.amb, cred=None)
        self.assertTrue(any("rimandato dalla coda" in a for a in rep["azioni"]))
        [ev] = self.eventi()
        self.assertEqual(ev["opzioni"]["tentativo"], 2)

    def test_in_pausa_niente_parte_e_dopo_salute_rimanda(self) -> None:
        self.amb.stato.metti_in_pausa(T0, "installazione")
        ev = lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex", tentativo=1)
        out = lavoro.esegui(self.amb, ev)
        self.assertIn("macchina in pausa", out)
        self.assertEqual(self.agente.lavori, [])
        self.assertEqual(self.marcatori(10)[-1].stato, "in-coda")
        testo = self.gh.comments[(REPO, 10)][-1]["body"]
        self.assertIn("macchina in pausa, nessun agente avviato", testo)
        self.assertIn("installazione", testo)
        # The same job again: one entry in the queue, and salute leaves it there.
        lavoro.esegui(self.amb, ev)
        rep = salute.controlla(self.amb, cred=None)
        self.assertEqual(self.eventi(), [])
        self.assertEqual([e["evento"] for e in self.amb.stato.in_attesa()], [ev])
        self.assertTrue(any("macchina in pausa" in a for a in rep["azioni"]))
        self.assertEqual(rep["pausa"]["motivo"], "installazione")
        # Pause off: the next round sends it, and then it starts.
        self.amb.stato.togli_pausa()
        rep = salute.controlla(self.amb, cred=None)
        self.assertEqual(self.eventi(), [ev])
        self.assertNotIn("pausa", rep)
        self.agente.azioni = [lambda let, lav: None]
        self.assertNotIn("macchina in pausa", lavoro.esegui(self.amb, ev))
        self.assertEqual(len(self.agente.lavori), 1)

    def test_quota_dopo_la_pubblicazione_e_ripresa(self) -> None:
        # G15 with quota-finta (and a real quota that ends right after the
        # push): the agent had published everything before the stop. The
        # resumed attempt finds nothing to add: that is not «incompleto».
        gh = self.gh

        def pubblica_poi_quota(let, lav):
            gh.nuova_pr(REPO, 20, 10, "a" * 40)
            let.esito = {"stato": "finito", "pr": 20, "sha": "a" * 40}
            let.quota = True
            let.riavvio_quota = "5:00 PM"

        def niente_da_aggiungere(let, lav):
            let.esito = {"stato": "finito", "pr": 20, "sha": "a" * 40}
        self.agente.azioni = [pubblica_poi_quota, niente_da_aggiungere]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("quota", out)
        self.amb.ora = lambda: T0 + dt.timedelta(hours=18)
        salute.controlla(self.amb, cred=None)
        [ev] = self.eventi()
        self.gh.controlli(REPO, "a" * 40, ("test", "in_progress", None))
        out = lavoro.esegui(self.amb, ev)
        self.assertIn("attesa CI", out)
        self.assertEqual(self.agente.lavori[-1].scelta.impegno, "high")

    def test_credenziale_sblocca_solo_con_accesso_rifatto(self) -> None:
        # F2, 20/12/2026: a token revoked on the server still gives "ok" from
        # the CLI status; only a login saved after the block unblocks.
        def revocato(let, lav):
            let.credenziale = True
            let.errori = ["refresh token was revoked"]
        self.agente.azioni = [revocato, revocato]
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("credenziale", out)
        self.assertTrue(self.amb.stato.credenziale_bloccata("codex"))
        self.assertEqual(self.marcatori(10)[-1].stato, "in-coda")
        self.assertEqual(self.marcatori(10)[-1].tentativo, 2)

        def stato(salvato):
            return lambda agent: (0, f"Logged in using ChatGPT\naccesso salvato: {salvato}\n")
        self.amb.ora = lambda: T0 + dt.timedelta(hours=1)
        # Same file as before the block: still blocked, nothing sent, alarm.
        rep = salute.controlla(self.amb, cred=stato("2026-12-19T23:00:00Z"))
        self.assertTrue(self.amb.stato.credenziale_bloccata("codex"))
        self.assertFalse(rep["credenziali"]["codex"]["ok"])
        self.assertTrue(any("ancora bloccata" in a for a in rep["azioni"]))
        self.assertTrue(any(t == "Accesso da rifare" for t, _ in self.notifiche))
        self.assertEqual(self.eventi(), [])
        # No date at all (an older avvia-agente): still blocked.
        salute.controlla(self.amb, cred=lambda agent: (0, "Logged in using ChatGPT"))
        self.assertTrue(self.amb.stato.credenziale_bloccata("codex"))
        # A new login: unblocked; the next round sends the job again.
        rep = salute.controlla(self.amb, cred=stato("2026-12-20T00:30:00Z"))
        self.assertFalse(self.amb.stato.credenziale_bloccata("codex"))
        self.assertTrue(any("di nuovo valida" in a for a in rep["azioni"]))
        salute.controlla(self.amb, cred=stato("2026-12-20T00:30:00Z"))
        [ev] = self.eventi()
        self.assertEqual(ev["opzioni"]["tentativo"], 2)
        # The job from the queue runs as attempt 2, not 3 (it skipped one).
        lavoro.esegui(self.amb, ev)
        avviati = [m.tentativo for m in self.marcatori(10) if m.stato == "avviato"]
        self.assertEqual(avviati, [1, 2])
        self.assertEqual(self.marcatori(10)[-1].tentativo, 3)

    def test_salute_lascia_in_coda_con_il_disco_pieno(self) -> None:
        # G11, F2 21/12/2026: with the disk still full a job sent again from
        # the queue only goes back in it (one job and one notification more).
        spazio = [5.0]
        self.amb.spazio_libero_gb = lambda p: spazio[0]
        ev = lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex", tentativo=1)
        self.assertIn("spazio insufficiente", lavoro.esegui(self.amb, ev))
        rep = salute.controlla(self.amb, cred=None)
        self.assertEqual(self.eventi(), [])
        self.assertEqual([e["evento"] for e in self.amb.stato.in_attesa()], [ev])
        self.assertTrue(any("coda ferma" in a for a in rep["azioni"]))
        self.assertEqual(rep["spazio_gb"], 5.0)
        # Space back: the next round sends it.
        spazio[0] = 50.0
        rep = salute.controlla(self.amb, cred=None)
        self.assertEqual(self.eventi(), [ev])
        self.assertEqual(self.amb.stato.in_attesa(), [])
        self.assertFalse(any("coda ferma" in a for a in rep["azioni"]))

    def test_salute_libera_il_disco_prima_di_misurarlo(self) -> None:
        # With the disk full no session starts: the cleanup of «Salute» must
        # come before the measure, or the queue would wait for the owner.
        spazio = [5.0]
        self.amb.spazio_libero_gb = lambda p: spazio[0]
        ev = lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex", tentativo=1)
        lavoro.esegui(self.amb, ev)

        def pulizia(agent: str) -> tuple[int, str]:
            if agent == "claude":
                return 1, "sudo: non riuscito"
            spazio[0] = 50.0
            return 0, "tg-1\ntg-2\n"
        rep = salute.controlla(self.amb, cred=None, pulizia=pulizia)
        self.assertEqual(self.eventi(), [ev])
        self.assertIn("build vecchie tolte (codex): tg-1, tg-2", rep["azioni"])
        self.assertIn("pulizia delle build di claude non riuscita: sudo: non riuscito", rep["azioni"])
        rep = salute.controlla(self.amb, cred=None, pulizia=lambda agent: (0, ""))
        self.assertFalse(any("build" in a for a in rep["azioni"]))

    def _orologio(self) -> list:
        t, pause = [T0], []

        def dormi(s: float) -> None:
            pause.append(s)
            t[0] += dt.timedelta(seconds=s)
        self.amb.ora = lambda: t[0]
        self.amb.dormi = dormi
        return pause

    def test_github_giu_alla_fine_della_sessione(self) -> None:
        # G6, F2 21/12/2026: GitHub unreachable when the session ends. The
        # supervisor waits for it instead of crashing at the first read.
        pause = self._orologio()

        def esegue_poi_rete_giu(let, lav):
            self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
            let.esito = {"stato": "finito", "pr": 20, "sha": "a" * 40}
            self.gh.giu = 5
        self.agente.azioni = [esegue_poi_rete_giu]
        self.gh.controlli(REPO, "a" * 40, ("test", "in_progress", None))
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("attesa CI", out)
        self.assertEqual(pause, [60.0] * 5)
        self.assertEqual(self.marcatori(20)[-1].stato, "attesa-ci")

    def test_github_giu_troppo_a_lungo(self) -> None:
        # Past the wait the job fails as before: the marker stays "avviato",
        # nothing else is written, and «Salute» sends the job again later.
        pause = self._orologio()

        def esegue_poi_rete_giu(let, lav):
            let.esito = {"stato": "incompleto", "motivo": "api.github.com non risponde"}
            self.gh.giu = 10**6
        self.agente.azioni = [esegue_poi_rete_giu]
        with self.assertRaises(urllib.error.URLError):
            lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertEqual(sum(pause), 15 * 60)
        self.gh.giu = 0
        self.assertEqual([m.stato for m in self.marcatori(10)], ["avviato"])
        self.assertEqual(self.eventi(), [])

    def test_riprese_dopo_crash(self) -> None:
        ev = lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex")
        guasti_env = "dopo-avviato"
        import os
        os.environ["CATENA_GUASTO"] = guasti_env
        try:
            for _ in range(3):
                guasti._FIRED.clear()
                with self.assertRaises(guasti.Guasto):
                    lavoro.esegui(self.amb, ev)
        finally:
            del os.environ["CATENA_GUASTO"]
        self.assertEqual(lavoro.riprese(self.marcatori(10), "10-esecuzione-g0"), 3)
        out = lavoro.esegui(self.amb, ev)
        self.assertIn("fermato dopo 3 riprese", out)
        self.assertIn("ferma", self.gh.etichette_di(REPO, 10))

    def test_caduta_dopo_agente_lavoro_gia_pubblicato(self) -> None:
        # G2 (F2): the run died after the agent had opened the PR. The next
        # attempt finds the work on GitHub and publishes nothing new: that is
        # not an incomplete job, the PR is new since the first crashed run.
        def apre_la_pr(let, lav):
            self.gh.nuova_pr(REPO, 20, 10, "a" * 40)
            let.esito = {"stato": "finito", "sha": "a" * 40}

        def trova_tutto_fatto(let, lav):
            let.esito = {"stato": "finito", "sha": "a" * 40}
        self.agente.azioni = [apre_la_pr, trova_tutto_fatto]
        ev = lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex")
        import os
        os.environ["CATENA_GUASTO"] = "dopo-agente"
        try:
            guasti._FIRED.clear()
            with self.assertRaises(guasti.Guasto):
                lavoro.esegui(self.amb, ev)
        finally:
            del os.environ["CATENA_GUASTO"]
        out = lavoro.esegui(self.amb, ev)
        self.assertIn("attesa CI", out)
        self.assertEqual(len([n for (r, n) in self.gh.issues if r == REPO and n == 20]), 1)
        self.assertEqual([m.tentativo for m in self.marcatori(20) if m.stato == "attesa-ci"], [2])
        self.assertEqual(self.eventi(), [])

    def test_ruolo_sbagliato_rifiutato(self) -> None:
        with self.assertRaises(lavoro.Rifiuto):
            lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "claude"))
        with self.assertRaises(lavoro.Rifiuto):
            lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "revisione", 1, "claude"))

    def test_decisione_aspetta(self) -> None:
        self.gh.aggiungi_etichetta(REPO, 10, "decisione")
        out = lavoro.esegui(self.amb, lavoro.evento(REPO, 10, None, "esecuzione", 0, "codex"))
        self.assertIn("decisione", out)
        self.assertEqual(self.agente.lavori, [])


class CiTest(Base):
    def setUp(self) -> None:
        super().setUp()
        self.gh.nuova_pr(REPO, 20, 10, "d" * 40)
        m = protocollo.Marcatore(id="10-esecuzione-g0", catena=f"{REPO}#10", pr=20, ruolo="esecuzione",
                                 giro=0, agente="codex", esecutore="codex", sha="d" * 40, stato="attesa-ci")
        self.gh.commento_di(REPO, 20, m.testo())

    def test_rossa_correzioni_poi_analisi(self) -> None:
        for k in (1, 2, 3):
            sha = f"{k}" * 40
            self.gh.push(REPO, 20, sha)
            m = protocollo.Marcatore(id=f"10-x-{k}", catena=f"{REPO}#10", pr=20, ruolo="correzioni-ci" if k > 1 else "esecuzione",
                                     giro=k - 1, agente="codex", esecutore="codex", sha=sha, stato="attesa-ci")
            self.gh.commento_di(REPO, 20, m.testo())
            self.gh.controlli(REPO, sha, ("test", "completed", "failure"),
                              ("Separazione dei riferimenti", "completed", "success"),
                              ("Puntatore del sottomodulo", "completed", "success"))
            ci.gestisci(self.amb, {"repo": REPO, "sha": sha, "pr": 20})
            [ev] = self.eventi()
            self.assertEqual(ev["ruolo"], "correzioni-ci")
            # record the correction job as the machine would
            self.gh.commento_di(REPO, 20, protocollo.Marcatore(
                id=protocollo.id_lavoro(10, "correzioni-ci", ev["giro"]), catena=f"{REPO}#10", pr=20,
                ruolo="correzioni-ci", giro=ev["giro"], agente="codex", esecutore="codex",
                stato="avviato").testo())
        sha = "e" * 40
        self.gh.push(REPO, 20, sha)
        self.gh.commento_di(REPO, 20, protocollo.Marcatore(
            id="10-correzioni-ci-g3", catena=f"{REPO}#10", pr=20, ruolo="correzioni-ci", giro=3,
            agente="codex", esecutore="codex", sha=sha, stato="attesa-ci", tentativo=2).testo())
        self.gh.controlli(REPO, sha, ("test", "completed", "failure"),
                          ("Separazione dei riferimenti", "completed", "success"),
                          ("Puntatore del sottomodulo", "completed", "success"))
        ci.gestisci(self.amb, {"repo": REPO, "sha": sha, "pr": 20})
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["agente"]), ("analisi", "claude"))

    def test_rilancio_una_volta(self) -> None:
        self.gh.controlli(REPO, "d" * 40, ("test", "completed", "cancelled"),
                          ("Separazione dei riferimenti", "completed", "success"),
                          ("Puntatore del sottomodulo", "completed", "success"))
        out = ci.gestisci(self.amb, {"repo": REPO, "sha": "d" * 40, "pr": 20})
        self.assertIn("rilancio", out[0])
        self.assertEqual(self.gh.rilanci, [77])
        out = ci.gestisci(self.amb, {"repo": REPO, "sha": "d" * 40, "pr": 20})
        self.assertIn("correzione 1", out[0])
        self.assertEqual(self.gh.rilanci, [77])

    def test_caduta_prima_del_marcatore_ripetuta_dopo_la_revisione(self) -> None:
        # G3 (F2): «CI finita» dies after sending the review, before closing
        # the wait. With one runner, the repeated job runs after the review
        # has written its round: it must not send a second review (giro 2).
        self.gh.controlli(REPO, "d" * 40, ("test", "completed", "success"),
                          ("Separazione dei riferimenti", "completed", "success"),
                          ("Puntatore del sottomodulo", "completed", "success"))
        import os
        os.environ["CATENA_GUASTO"] = "prima-transizione"
        try:
            guasti._FIRED.clear()
            with self.assertRaises(guasti.Guasto):
                ci.gestisci(self.amb, {"repo": REPO, "sha": "d" * 40, "pr": 20})
        finally:
            del os.environ["CATENA_GUASTO"]
        [ev] = self.eventi()
        self.assertEqual((ev["ruolo"], ev["giro"]), ("revisione", 1))
        # The review runs as the machine would: marker, round, outcome.
        rev = protocollo.Marcatore(id=protocollo.id_lavoro(10, "revisione", 1), catena=f"{REPO}#10",
                                   pr=20, ruolo="revisione", giro=1, agente="claude", esecutore="codex",
                                   sha="d" * 40, stato="avviato")
        self.gh.commento_di(REPO, 20, rev.testo())
        self.gh.commento_di(REPO, 20, "Revisione di Claude\n\nGiro di revisione: 1\n\n[facoltativa] y")
        self.gh.commento_di(REPO, 20, rev.con(stato="concluso").testo())
        out = ci.gestisci(self.amb, {"repo": REPO, "sha": "d" * 40, "pr": 20})
        self.assertIn("già partito", out[0])
        self.assertEqual(self.eventi(), [])
        # The wait is closed: a later «CI finita» finds nothing to do.
        out = ci.gestisci(self.amb, {"repo": REPO, "sha": "d" * 40, "pr": 20})
        self.assertIn("nessun lavoro in attesa", out[0])
        self.assertEqual(self.eventi(), [])

    def test_commit_superato_ignorato(self) -> None:
        self.gh.push(REPO, 20, "f" * 40)
        out = ci.gestisci(self.amb, {"repo": REPO, "sha": "d" * 40, "pr": 20})
        self.assertIn("ignorato", out[0])


class DueRepositoryTest(Base):
    """Two repositories, the same issue and pull request numbers: nothing mixes."""

    ALTRO = "Matleyx78/solid-space-prova"

    def setUp(self) -> None:
        super().setUp()
        self.gh.nuova_issue(self.ALTRO, 10, ["agente:claude", "pacchetto", "media"], "[PS9] prova")

    def test_catene_con_gli_stessi_numeri(self) -> None:
        shas = {REPO: "a" * 40, self.ALTRO: "b" * 40}

        def pubblica(let, lav):
            self.gh.nuova_pr(lav.repo, 20, 10, shas[lav.repo])
            let.esito = {"stato": "finito", "sha": shas[lav.repo]}
        self.agente.azioni = [pubblica, pubblica]
        for repo, agente in ((REPO, "codex"), (self.ALTRO, "claude")):
            lavoro.esegui(self.amb, lavoro.evento(repo, 10, None, "esecuzione", 0, agente))
        self.assertEqual(len({l.clone for l in self.agente.lavori}), 2)
        self.assertEqual(self.eventi(), [])

        # Only the second repository turns green, with its own expected checks.
        for repo, sha in shas.items():
            self.gh.controlli(repo, sha, ("test", "completed", "success"))
            ci.gestisci(self.amb, {"repo": repo, "sha": sha, "pr": 20})
        [ev] = self.eventi()
        self.assertEqual((ev["repo"], ev["ruolo"], ev["agente"]), (self.ALTRO, "revisione", "codex"))
        for repo in shas:
            catene = {m.catena for n in (10, 20)
                      for m in protocollo.dai_commenti(self.gh.comments.get((repo, n), []), "Matleyx78")}
            self.assertEqual(catene, {f"{repo}#10"})

    def test_coda_e_salute(self) -> None:
        self.amb.stato.sospendi("codex", T0 + dt.timedelta(hours=1), "quota")
        self.gh.issues[(self.ALTRO, 10)]["labels"][0]["name"] = "agente:codex"
        for repo in (REPO, self.ALTRO):
            lavoro.esegui(self.amb, lavoro.evento(repo, 10, None, "esecuzione", 0, "codex"))
        self.assertEqual(len(self.amb.stato.in_attesa()), 2)
        self.amb.ora = lambda: T0 + dt.timedelta(hours=2)
        salute.controlla(self.amb, cred=None)
        self.assertEqual({e["repo"] for e in self.eventi()}, {REPO, self.ALTRO})


if __name__ == "__main__":
    unittest.main()
