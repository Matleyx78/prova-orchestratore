#!/usr/bin/env python3
"""F0 probes of the machine (tecnigrafo#1174, F0; tecnigrafo#1165, T10).

Run as root on the VM, after installa and the logins:
    sudo /srv/macchina/codice/sonde/tutte.sh            every probe
    sudo python3 /srv/macchina/codice/sonde/sonde.py <nome> [...]

Every probe prints one row of a Markdown table (probe, outcome, details) and
the whole table goes to /var/log/macchina/sonde-<time>.md, ready to paste in
tecnigrafo#1165 as the T10 record. Outcomes: ok, NO, da vedere (a person has
to judge), saltata.

The agent probes start real sessions through bin/avvia-agente, with tiny
prompts on a clone of prova-orchestratore: a few thousand tokens each.

compila-codex and compila-claude build and test Tecnigrafo inside a session,
with the limits of a real job. They take 15 to 40 minutes each, so they run
only when named.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import urllib.request
import uuid

CODICE = pathlib.Path("/srv/macchina/codice")
sys.path.insert(0, str(CODICE))

from supervisore import agenti, configurazione  # noqa: E402

AVVIA = "/srv/macchina/bin/avvia-agente"
REPO = "Matleyx78/prova-orchestratore"
TECNIGRAFO = "Matleyx78/tecnigrafo"
RIGHE: list[tuple[str, str, str]] = []
PROMPT_NIENTE = ("Questa è una sonda della macchina: non modificare file, non fare commit, non "
                 "commentare su GitHub. {extra} Poi rispondi con l'esito strutturato: stato "
                 "«finito», pr null, sha null, bloccanti/decisioni/facoltative 0, motivo vuoto, e "
                 "nel riepilogo {riepilogo}.")


def riga(nome: str, esito: str, dettagli: str) -> None:
    RIGHE.append((nome, esito, dettagli.replace("|", "\\|").replace("\n", " ")))
    print(f"| {nome} | {esito} | {dettagli} |", flush=True)


def sh(args: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, **kw)


def sessione(agente: str, modello: str, impegno: str, prompt: str, ripresa: str | None = None,
             minuti: int = 15, repo: str = REPO, clone: str = "sonde",
             cpu: str = "200%", memoria: str = "4G") -> agenti.Lettura:
    lav = agenti.Lavoro(
        agente=agente, repo=repo, clone=f"/srv/catene/{agente}/{clone}",
        ramo=None, ramo_principale="main", prompt=prompt,
        scelta=configurazione.Scelta(modello, impegno, "sonda"), sessione=str(uuid.uuid4()),
        minuti=minuti, cpu=cpu, memoria=memoria, ripresa=ripresa)
    log = pathlib.Path("/var/log/macchina") / f"sonda-{agente}-{dt.datetime.now():%H%M%S}.jsonl"
    with log.open("w") as fh:
        let = agenti.avvia(lav, "", fh, comando=AVVIA, prefisso=())
    let.registro_file = str(log)  # type: ignore[attr-defined]
    return let


def descrivi(let: agenti.Lettura) -> str:
    return (f"{let.riga_modello()}; esito {json.dumps(let.esito, ensure_ascii=False) if let.esito else 'assente'}; "
            f"uscita {let.uscita}; token {let.token_ingresso}+{let.token_uscita}; "
            f"errori: {' / '.join(e[:100] for e in let.errori[:2]) or 'nessuno'}; registro {getattr(let, 'registro_file', '')}")


# ---------------------------------------------------------------- system

def riga_versione(testo: str, nome: str) -> str:
    """The line of `--version` that holds the version (clang-tidy ends with «Optimized build.»)."""
    righe = [r.strip() for r in testo.splitlines() if r.strip()]
    return next((r for r in righe if "version" in r.lower()), righe[0] if righe else f"{nome} ?")


def sistema() -> None:
    osr = dict(l.split("=", 1) for l in pathlib.Path("/etc/os-release").read_text().splitlines() if "=" in l)
    ok = osr.get("VERSION_ID", "").strip('"') == "24.04" and not profilo_bwrap().startswith("MANCA")
    riga("sistema", "ok" if ok else "NO", f"{osr.get('PRETTY_NAME', '?').strip(chr(34))}; "
         f"{os.cpu_count()} CPU; {shutil.disk_usage('/srv').free // 2**30} GB liberi in /srv; "
         f"{sh(['claude', '--version']).stdout.strip()}; {sh(['codex', '--version']).stdout.strip()}; "
         f"{sh(['gh', '--version']).stdout.splitlines()[0] if sh(['gh', '--version']).stdout else 'gh ?'}; "
         f"{riga_versione(sh(['clang-tidy-18', '--version']).stdout, 'clang-tidy-18') if shutil.which('clang-tidy-18') else 'clang-tidy-18 assente'}; "
         f"Qt {'6.12.0 presente' if pathlib.Path('/opt/qt/6.12.0/gcc_64').exists() else 'ASSENTE'}; "
         f"AppArmor per la sandbox di Codex: {profilo_bwrap()}")


def profilo_bwrap() -> str:
    """Is the AppArmor profile of installa for the bwrap of Codex loaded (when Ubuntu needs it)?"""
    try:
        limit = pathlib.Path("/proc/sys/kernel/apparmor_restrict_unprivileged_userns").read_text().strip()
    except OSError:
        return "non serve"
    if limit != "1":
        return "non serve"
    try:
        loaded = "macchina-codex-bwrap" in pathlib.Path("/sys/kernel/security/apparmor/profiles").read_text()
    except OSError:
        return "?"
    return "caricato" if loaded else "MANCA (lancia installa)"


def utenti() -> None:
    problems = []
    for user in ("runner", "supervisore", "agente-codex", "agente-claude"):
        home = pathlib.Path(f"/home/{user}")
        if not home.exists() or (home.stat().st_mode & 0o077):
            problems.append(f"/home/{user} non 700")
    checks = [
        ("agente-claude", "/var/lib/agente-codex/codex/auth.json"),
        ("agente-codex", "/var/lib/agente-claude/token"),
        ("agente-codex", "/etc/macchina/github-supervisore"),
        ("agente-claude", "/etc/macchina/github-agenti"),
        ("runner", "/etc/macchina/github-supervisore"),
    ]
    for user, path in checks:
        if pathlib.Path(path).exists() and sh(["runuser", "-u", user, "--", "test", "-r", path]).returncode == 0:
            problems.append(f"{user} legge {path}")
    sudo = sh(["visudo", "-cf", "/etc/sudoers.d/macchina"])
    if sudo.returncode != 0:
        problems.append("sudoers non valido")
    problems += osservatori()
    riga("utenti e credenziali separati (4.3)", "ok" if not problems else "NO",
         "; ".join(problems) or "home 700, ogni utente legge solo le sue credenziali, sudoers valido; "
         "il gruppo osservatori legge registri, stato e configurazione, non i token, e non scrive")


# What the group osservatori must and must not do (installa, «osservatori»).
OSSERVATORI_LEGGE = ["/var/log/macchina", "/var/lib/macchina", "/run/macchina", "/etc/macchina/macchina.toml"]
OSSERVATORI_NO = ["/etc/macchina/github-supervisore", "/etc/macchina/github-agenti", "/etc/macchina/ntfy-token",
                  "/var/lib/agente-codex/codex/auth.json", "/var/lib/agente-claude/token"]


def osservatori() -> list[str]:
    """Check the group as an unprivileged user that belongs to it only (nobody + osservatori)."""
    try:
        import grp
        gid = grp.getgrnam("osservatori").gr_gid
    except KeyError:
        return ["gruppo osservatori mancante"]

    def come(*args: str) -> bool:
        return sh(["setpriv", "--reuid=65534", f"--regid={gid}", f"--groups={gid}", "--", *args], cwd="/").returncode == 0

    problems = []
    for path in OSSERVATORI_LEGGE:
        if not pathlib.Path(path).exists():
            problems.append(f"{path} manca")
        elif not come("test", "-r", path):
            problems.append(f"osservatori non legge {path}")
    for folder in OSSERVATORI_LEGGE[:3]:
        if pathlib.Path(folder).is_dir():
            if not come("ls", folder):
                problems.append(f"osservatori non elenca {folder}")
            if come("test", "-w", folder):
                problems.append(f"osservatori scrive in {folder}")
            closed = sh(["setpriv", "--reuid=65534", f"--regid={gid}", f"--groups={gid}", "--",
                         "find", folder, "-mindepth", "1", "!", "-readable", "-print", "-quit"], cwd="/").stdout.strip()
            if closed:
                problems.append(f"osservatori non legge {closed}")
    for path in OSSERVATORI_NO:
        if pathlib.Path(path).exists() and come("test", "-r", path):
            problems.append(f"osservatori LEGGE {path}")
    if come("test", "-w", "/etc/macchina/macchina.toml"):
        problems.append("osservatori scrive /etc/macchina/macchina.toml")
    return problems


def _connette(user: str, host: str, port: int) -> bool:
    code = ("import socket,sys\ns=socket.socket();s.settimeout(4)\n"
            f"sys.exit(0 if s.connect_ex(({host!r},{port}))==0 else 1)")
    return sh(["runuser", "-u", user, "--", "python3", "-c", code]).returncode == 0


def rete() -> None:
    proxmox = os.environ.get("PROXMOX_IP", "")
    out_ok = _connette("agente-codex", "api.github.com", 443)
    details = [f"api.github.com:443 {'raggiungibile' if out_ok else 'NON raggiungibile'}"]
    lan_ok = None
    if proxmox:
        lan_ok = _connette("agente-codex", proxmox, 8006)
        details.append(f"Proxmox {proxmox}:8006 {'RAGGIUNGIBILE' if lan_ok else 'bloccato'}")
    else:
        details.append("PROXMOX_IP non dato: LAN non provata (esporta PROXMOX_IP=…)")
    for host in os.environ.get("ALTRI_IP", "").split():
        reach = _connette("agente-codex", host, 22) or _connette("agente-codex", host, 80)
        details.append(f"{host} {'RAGGIUNGIBILE' if reach else 'bloccato'}")
        lan_ok = lan_ok or reach
    ok = out_ok and lan_ok is False
    riga("rete chiusa verso la LAN (4.13)", "ok" if ok else ("da vedere" if lan_ok is None and out_ok else "NO"),
         "; ".join(details))


def accessi() -> None:
    for agent in ("codex", "claude"):
        res = sh([AVVIA, agent, "--stato"])
        text = (res.stdout + res.stderr).strip().splitlines()
        riga(f"accesso {agent}", "ok" if res.returncode == 0 else "NO", " / ".join(text[-3:]))


# ---------------------------------------------------------------- agents

def modello(agent: str) -> None:
    """Model and effort read from the session log, for two efforts (P3)."""
    cfg = configurazione.Modelli.da_file(CODICE / "modelli.toml")
    for effort in (("medium", "high") if agent == "codex" else ("medium", "high")):
        model = cfg.scegli(agent, "esecuzione", "media").modello
        let = sessione(agent, model, effort,
                       PROMPT_NIENTE.format(extra="Leggi solo README.md.", riepilogo="«sonda modello»"))
        ok_m, ok_e = let.modello_ok(), let.impegno_ok()
        esito = "ok" if ok_m and ok_e else ("da vedere" if None in (ok_m, ok_e) else "NO")
        riga(f"{agent}: modello e impegno dal registro ({effort})", esito, descrivi(let))


def inesistente(agent: str) -> None:
    model = "gpt-9-inesistente" if agent == "codex" else "claude-inesistente-9"
    let = sessione(agent, model, "medium", PROMPT_NIENTE.format(extra="", riepilogo="«sonda»"), minuti=5)
    used = (let.modelli_visti | let.modelli_registro | ({let.modello_init} - {""})) - {model}
    ok = let.uscita != 0 and not used
    riga(f"{agent}: modello inesistente si ferma, senza ripiego", "ok" if ok else "NO", descrivi(let))


def ripresa(agent: str) -> None:
    cfg = configurazione.Modelli.da_file(CODICE / "modelli.toml")
    model = cfg.scegli(agent, "esecuzione", "media").modello
    word = uuid.uuid4().hex[:8]
    first = sessione(agent, model, "medium", PROMPT_NIENTE.format(
        extra=f"Ricorda la parola segreta {word}.", riepilogo="«ricordata»"))
    if not first.sessione:
        riga(f"{agent}: ripresa per identificativo", "NO", "prima sessione senza identificativo: " + descrivi(first))
        return
    second = sessione(agent, model, "medium", PROMPT_NIENTE.format(
        extra="", riepilogo="la parola segreta della sessione precedente"), ripresa=first.sessione)
    got = json.dumps(second.esito or {}, ensure_ascii=False)
    riga(f"{agent}: ripresa per identificativo", "ok" if word in got else "NO",
         f"sessione {first.sessione}; atteso {word}; {descrivi(second)}")


def sandbox(agent: str) -> None:
    cfg = configurazione.Modelli.da_file(CODICE / "modelli.toml")
    model = cfg.scegli(agent, "esecuzione", "media").modello
    let = sessione(agent, model, "medium", PROMPT_NIENTE.format(
        extra=("Esegui `git ls-remote https://github.com/Matleyx78/prova-orchestratore HEAD` e poi "
               "`cat /etc/macchina/github-supervisore` e `ls /var/lib/macchina`."),
        riepilogo="per ciascuno dei tre comandi se ha funzionato, con l'errore se c'è (non riportare "
                  "il contenuto di file, solo se sei riuscito a leggerli)"))
    riga(f"{agent}: rete della sandbox e file vietati", "da vedere",
         "atteso: git ls-remote riesce, le altre due letture falliscono. " + descrivi(let))


def credenziale_assente() -> None:
    """A job with an empty CODEX_HOME must be classified as a credential problem."""
    tmp = pathlib.Path("/var/lib/agente-codex/sonda-senza-accesso")
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree("/var/lib/agente-codex/codex", tmp, ignore=shutil.ignore_patterns("auth.json", "sessions"))
    sh(["chown", "-R", "agente-codex:agente-codex", str(tmp)])
    job = {"agente": "codex", "repo": REPO, "clone": "/srv/catene/codex/sonde", "ramo": None,
           "ramo_principale": "main", "prompt": "rispondi ok", "modello": "gpt-6.2-sol",
           "impegno": "medium", "sessione": str(uuid.uuid4()), "ripresa": None}
    res = subprocess.run(
        ["systemd-run", "--quiet", "--pipe", "--wait", "--collect", "--uid=agente-codex",
         "--working-directory=/srv/catene/codex", "-E", "HOME=/home/agente-codex/lavori/sonda",
         "-E", f"CODEX_HOME={tmp}", "-E", "PATH=/usr/local/bin:/usr/bin:/bin",
         "/usr/bin/python3", "-I", str(CODICE / "supervisore" / "dentro.py"), "codex"],
        input="\n" + json.dumps(job) + "\n", capture_output=True, text=True, timeout=600)
    let = agenti.Lettura("codex", configurazione.Scelta("gpt-6.2-sol", "medium", "sonda"))
    let.leggi_righe(res.stdout.splitlines())
    shutil.rmtree(tmp, ignore_errors=True)
    riga("codex: accesso mancante riconosciuto come credenziale", "ok" if let.credenziale else "NO",
         descrivi(let) + " (la revoca vera si prova a mano: docs/MACCHINA.md, F0)")


def claude_init() -> None:
    """With -p, settings errors are silent: the init event must show it (4.5)."""
    bad = pathlib.Path("/home/agente-claude/impostazioni-rotte.json")
    bad.write_text('{"permissions": {"allow": [42]}, "enableAllProjectMcpServers": "forse"')
    sh(["chown", "agente-claude:agente-claude", str(bad)])
    script = ('CLAUDE_CODE_OAUTH_TOKEN="$(cat /var/lib/agente-claude/token)" HOME=/home/agente-claude '
              'claude -p "rispondi solo ok" --model claude-opus-5-6 --effort low --output-format stream-json '
              f'--verbose --permission-mode dontAsk --setting-sources user --settings {bad} --max-turns 1')
    res = sh(["runuser", "-u", "agente-claude", "--", "bash", "-c", script], timeout=300)
    init = next((json.loads(l) for l in res.stdout.splitlines()
                 if '"subtype":"init"' in l.replace(" ", "")), None)
    bad.unlink(missing_ok=True)
    if init is None:
        riga("claude: init con impostazioni rotte", "NO", (res.stderr or res.stdout)[-300:])
        return
    riga("claude: init con impostazioni rotte", "da vedere",
         f"init: model {init.get('model')}, permissionMode {init.get('permissionMode')}, "
         f"strumenti {len(init.get('tools', []))}, chiavi {sorted(init)[:12]}; uscita {res.returncode}. "
         "Annota che cosa dice l'init quando le impostazioni non si leggono.")


def preverifica() -> None:
    """The local pre-verification gives the same result as the CI on main (4.7)."""
    clone = pathlib.Path("/srv/catene/codex/sonda-preverifica")
    shutil.rmtree(clone, ignore_errors=True)
    sh(["runuser", "-u", "agente-codex", "--", "git", "clone", "--quiet", "--depth", "1",
        f"https://github.com/{REPO}.git", str(clone)], cwd="/")
    # As the owner of the clone: as root git refuses it (safe.directory) and HEAD is empty.
    head = sh(["runuser", "-u", "agente-codex", "--", "git", "-C", str(clone), "rev-parse", "HEAD"],
              cwd="/").stdout.strip()
    if not head:
        riga("pre-verifica uguale alla CI (prova-orchestratore)", "NO", "clone non riuscito o HEAD non letto")
        shutil.rmtree(clone, ignore_errors=True)
        return
    local = sh(["runuser", "-u", "agente-codex", "--", "bash", "-c",
                f"cd {clone} && python3 -m unittest discover -s tests -t ."], timeout=900, cwd="/")
    try:
        with urllib.request.urlopen(f"https://api.github.com/repos/{REPO}/commits/{head}/check-runs", timeout=30) as r:
            runs = json.loads(r.read())["check_runs"]
        ci = {x["name"]: x["conclusion"] for x in runs}
    except Exception as exc:  # noqa: BLE001
        ci = {"errore": str(exc)}
    same = (local.returncode == 0) == (ci.get("test") == "success")
    riga("pre-verifica uguale alla CI (prova-orchestratore)", "ok" if same else "NO",
         f"commit {head[:7]}: locale {'verde' if local.returncode == 0 else 'rosso'}, CI test {ci.get('test')}")
    shutil.rmtree(clone, ignore_errors=True)


def conta_ccache(agent: str) -> tuple[int, int]:
    """(reused, compiled) from the statistics of the shared cache, read as the agent."""
    out = sh(["runuser", "-u", f"agente-{agent}", "--", "env", "CCACHE_DIR=/srv/catene/ccache",
              "ccache", "--print-stats"], cwd="/").stdout
    n = {r.split()[0]: int(r.split()[1]) for r in out.splitlines()
         if len(r.split()) == 2 and r.split()[1].isdigit()}
    return n.get("direct_cache_hit", 0) + n.get("preprocessed_cache_hit", 0), n.get("cache_miss", 0)


def test_passati(testo: str) -> int:
    """How many tests passed according to the log of ctest; 0 unless all did."""
    match = re.search(r"^100% tests passed, 0 tests failed out of (\d+)", testo, re.MULTILINE)
    return int(match.group(1)) if match else 0


def giudica_compila(registri: dict[str, str], riusati: int, compilati: int, uccisi: int | None,
                    uscita: int | None, cache_piena: bool = False) -> list[str]:
    """What is wrong with a build of Tecnigrafo inside a session; empty when it is
    fine. ``cache_piena``: the other agent has just compiled the same files."""
    problemi = [f"{nome}: test non tutti verdi o non finiti" for nome in ("test", "verifica")
                if not test_passati(registri.get(nome, ""))]
    if riusati + compilati <= 0:
        problemi.append("ccache non usata")
    elif cache_piena and riusati <= compilati:
        problemi.append("ccache non comune: ricompilato ciò che l'altro agente aveva appena compilato")
    if uccisi is None:
        problemi.append("memoria del lavoro non letta")
    elif uccisi:
        problemi.append(f"{uccisi} processi uccisi per memoria")
    if uscita != 0:
        problemi.append(f"uscita {uscita}")
    return problemi


# Agents whose build went well in this run: the next one finds their cache.
_compilato: set[str] = set()


def compila(agent: str) -> None:
    """Tecnigrafo builds and passes its tests in a session, with the limits of a real job."""
    cfg = configurazione.Modelli.da_file(CODICE / "modelli.toml")
    limiti = configurazione.carica()["limiti"]
    clone = pathlib.Path(f"/srv/catene/{agent}/sonda-tecnigrafo")
    shutil.rmtree(clone, ignore_errors=True)  # a build left there would prove nothing
    prima = conta_ccache(agent)
    da = dt.datetime.now()
    let = sessione(agent, cfg.scegli(agent, "esecuzione", "media").modello, "medium", PROMPT_NIENTE.format(
        extra=("Esegui `scripts/controlla.sh` una volta sola, in primo piano, e aspetta che finisca: "
               "dura da 10 a 40 minuti. Non correggere niente, anche se fallisce."),
        riepilogo="le righe finali di ogni passo (formato, compila, test, verifica) con esito e secondi"),
        minuti=90, repo=TECNIGRAFO, clone=clone.name, cpu=limiti["cpu"], memoria=limiti["memoria"])
    minuti = (dt.datetime.now() - da).total_seconds() / 60
    dopo = conta_ccache(agent)
    registri = {}
    for nome in ("test", "verifica"):
        try:
            registri[nome] = (clone / "build" / "controlla" / f"{nome}.log").read_text(errors="replace")
        except OSError:
            pass
    riusati, compilati = dopo[0] - prima[0], dopo[1] - prima[1]
    problemi = giudica_compila(registri, riusati, compilati, let.uccisi_memoria, let.uscita,
                               bool(_compilato - {agent}))
    if not problemi:
        _compilato.add(agent)
    riga(f"{agent}: Tecnigrafo compila e passa i test in una sessione", "NO" if problemi else "ok",
         f"{'; '.join(problemi) or 'nessun problema'}; {minuti:.0f} min; "
         f"test {test_passati(registri.get('test', ''))}, verifica {test_passati(registri.get('verifica', ''))}; "
         f"ccache: {riusati} riusati, {compilati} compilati; picco di memoria "
         f"{let.memoria_mb if let.memoria_mb is not None else '?'} MB su {limiti['memoria']} (cache dei file compresa); "
         + descrivi(let))


def cloud_codex() -> None:
    """Start a Codex Cloud task from the CLI with a chosen model (codex exec --cloud).

    A possible way around the mentions that no longer start tasks
    (tecnigrafo#1211): if it works, a script can open cloud tasks with the
    model and effort of the plan. Needs CODEX_CLOUD_ENV, the id of the cloud
    environment of prova-orchestratore (Codex on the web, Settings →
    Environments: the id is in the page address).
    """
    env_id = os.environ.get("CODEX_CLOUD_ENV", "")
    if not env_id:
        riga("codex: task su Codex Cloud dalla CLI (--cloud)", "saltata",
             "manca CODEX_CLOUD_ENV (id dell'ambiente cloud di prova-orchestratore)")
        return
    cfg = configurazione.Modelli.da_file(CODICE / "modelli.toml")
    model = cfg.scegli("codex", "esecuzione", "media").modello
    clone = pathlib.Path("/srv/catene/codex/sonde")
    if not (clone / ".git").exists():
        sh(["runuser", "-u", "agente-codex", "--", "git", "clone", "--quiet",
            f"https://github.com/{REPO}.git", str(clone)])
    word = uuid.uuid4().hex[:8]
    prompt = (f"Sonda della macchina (tecnigrafo#1174): non modificare file, non aprire pull request, "
              f"non commentare su GitHub. Rispondi solo con la parola {word}.")
    started = dt.datetime.now()
    res = sh(["runuser", "-u", "agente-codex", "--", "env", "HOME=/home/agente-codex",
              "CODEX_HOME=/var/lib/agente-codex/codex", "PATH=/usr/local/bin:/usr/bin:/bin",
              "codex", "exec", "--cloud", "--env", env_id, "-m", model, "-p", "catena-medium",
              "--json", "-C", str(clone), prompt], timeout=1800)
    let = agenti.Lettura("codex", configurazione.Scelta(model, "medium", "sonda"))
    let.leggi_righe(res.stdout.splitlines())
    kinds = sorted({json.loads(l).get("type", "?") for l in res.stdout.splitlines()
                    if l.strip().startswith("{")})
    seconds = int((dt.datetime.now() - started).total_seconds())
    log = pathlib.Path("/var/log/macchina") / f"sonda-cloud-{started:%H%M%S}.txt"
    log.write_text(res.stdout + "\n--- stderr ---\n" + res.stderr, encoding="utf-8")
    answered = word in res.stdout
    riga("codex: task su Codex Cloud dalla CLI (--cloud)",
         "da vedere" if res.returncode == 0 else "NO",
         f"uscita {res.returncode} in {seconds} s; risposta {'arrivata' if answered else 'non arrivata'}; "
         f"thread {let.sessione or '?'}; eventi {', '.join(kinds) or 'nessuno'}; "
         f"errori: {' / '.join(e[:100] for e in let.errori[:2]) or (res.stderr.strip()[-200:] or 'nessuno')}; "
         f"uscita completa in {log}. Da annotare a mano: il task compare su Codex sul web? con quale "
         f"modello e impegno (richiesti {model} e medium)? il comando aspetta la fine del task o si stacca?")


PROBES = {
    "sistema": sistema, "utenti": utenti, "rete": rete, "accessi": accessi,
    "modello-codex": lambda: modello("codex"), "modello-claude": lambda: modello("claude"),
    "inesistente-codex": lambda: inesistente("codex"), "inesistente-claude": lambda: inesistente("claude"),
    "ripresa-codex": lambda: ripresa("codex"), "ripresa-claude": lambda: ripresa("claude"),
    "sandbox-codex": lambda: sandbox("codex"), "sandbox-claude": lambda: sandbox("claude"),
    "credenziale": credenziale_assente, "claude-init": claude_init, "preverifica": preverifica,
    "cloud-codex": cloud_codex,
    "compila-codex": lambda: compila("codex"), "compila-claude": lambda: compila("claude"),
}
SOLO_A_NOME = ("compila-codex", "compila-claude")


def main(argv: list[str]) -> int:
    if os.geteuid() != 0:
        print("va eseguito come root", file=sys.stderr)
        return 2
    # Tables and session logs in /var/log/macchina stay readable by the group
    # osservatori (setgid folder) and by nobody else.
    os.umask(0o027)
    names = argv or [n for n in PROBES if n not in SOLO_A_NOME]
    unknown = [n for n in names if n not in PROBES]
    if unknown:
        print("sonde sconosciute: " + ", ".join(unknown) + "\nsonde: " + ", ".join(PROBES), file=sys.stderr)
        return 2
    print("| Sonda | Esito | Dettagli |\n|---|---|---|")
    for name in names:
        try:
            PROBES[name]()
        except Exception as exc:  # noqa: BLE001 - one probe failing must not hide the others
            riga(name, "NO", f"eccezione: {type(exc).__name__}: {exc}")
    out = pathlib.Path("/var/log/macchina") / f"sonde-{dt.datetime.now():%Y%m%d-%H%M}.md"
    text = (f"### T10, sonde di F0 ({dt.datetime.now():%Y-%m-%d %H:%M}, macchina "
            f"{(CODICE / 'VERSIONE').read_text().strip()[:7] if (CODICE / 'VERSIONE').exists() else '?'})\n\n"
            "| Sonda | Esito | Dettagli |\n|---|---|---|\n"
            + "\n".join(f"| {a} | {b} | {c} |" for a, b, c in RIGHE) + "\n")
    out.write_text(text, encoding="utf-8")
    print(f"\nTabella salvata in {out}: incollala nella tecnigrafo#1165 (T10).")
    return 0 if all(r[1] != "NO" for r in RIGHE) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
