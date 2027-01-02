#!/usr/bin/env python3
"""Run one agent session. Started by bin/avvia-agente as user agente-<name>.

stdin: first line the GitHub token for this job, second line the job (JSON,
see agenti.Lavoro.descrizione). stdout: the CLI's JSON events, plus events of
type "macchina.*" written here (version, session log, memory, exit code, errors).
With --pulizia (avvia-agente, called by «Salute»): remove old build folders
and the homes left by jobs that could not remove them.

Standard library only: it runs as the agent user, with the code of the
machine read-only in /srv/macchina/codice.
"""

from __future__ import annotations

import json
import os
import pathlib
import pwd
import re
import shutil
import subprocess
import sys
import time
from typing import NoReturn

CODICE = pathlib.Path(__file__).resolve().parent.parent
CATENE = pathlib.Path(os.environ.get("CATENA_DIR_CATENE", "/srv/catene"))
SCHEMA = CODICE / "schema" / "esito.json"
CLAUDE_SETTINGS = CODICE / "impostazioni" / "claude.json"
CODEX_HOME = pathlib.Path(os.environ.get("CODEX_HOME", "/var/lib/agente-codex/codex"))
CLAUDE_TOKEN = pathlib.Path(os.environ.get("CATENA_CLAUDE_TOKEN", "/var/lib/agente-claude/token"))
GIT_NAME = "Matleyx78"
GIT_EMAIL = "18114626+Matleyx78@users.noreply.github.com"
REPO_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]{1,200}$")
MODEL_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{1,60}$")
UUID_RE = re.compile(r"^[0-9a-f-]{8,64}$")
# Hours without a job after which the build folder of a clone goes away. Longer
# than the longest job (macchina.toml, minuti): a build in use is never touched.
ORE_BUILD = 4
# How deep in a clone a build folder is looked for (third_party/x/build/ci is 4).
PROFONDITA_BUILD = 5

CLAUDE_TOOLS = ",".join([
    "Read", "Edit", "Write", "Glob", "Grep",
    "Bash(gh:*)", "Bash(git:*)", "Bash(python3:*)", "Bash(ls:*)", "Bash(cat:*)",
    "Bash(scripts/controlla.sh:*)", "Bash(bash scripts/controlla.sh:*)",
    "Bash(scripts/ci-errori.sh:*)", "Bash(bash scripts/ci-errori.sh:*)",
    # The measure of the packages at the closing of a stage (tecnigrafo#1262),
    # launched as its documents write it, without python3 in front.
    "Bash(scripts/misura_pacchetti.py:*)",
    "Bash(cmake:*)", "Bash(ctest:*)", "Bash(ninja:*)",
    "Bash(clang-format:*)", "Bash(clang-format-18:*)", "Bash(jq:*)",
])


def emit(kind: str, **data) -> None:
    print(json.dumps({"type": f"macchina.{kind}", **data}), flush=True)


def fail(message: str, code: int = 2) -> NoReturn:
    emit("errore", messaggio=message)
    emit("uscita", codice=code)
    sys.exit(code)


def run(args: list[str], cwd: pathlib.Path | None = None, env=None) -> None:
    res = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True)
    if res.returncode != 0:
        tail = (res.stderr or res.stdout).strip().splitlines()[-3:]
        fail(f"{' '.join(args[:3])} fallito: {' | '.join(tail)}")


def prepare_home(token: str) -> dict:
    home = pathlib.Path(os.environ["HOME"])
    home.mkdir(parents=True, exist_ok=True)
    # The token stays in the environment; git reads it through this helper.
    (home / ".gitconfig").write_text(
        "[user]\n"
        f"\tname = {GIT_NAME}\n"
        f"\temail = {GIT_EMAIL}\n"
        "[credential \"https://github.com\"]\n"
        "\thelper = \"!f() { echo username=x-access-token; echo password=$GH_TOKEN; }; f\"\n"
        "[advice]\n\tdetachedHead = false\n",
        encoding="utf-8",
    )
    env = dict(os.environ)
    env.update({
        "GH_TOKEN": token,
        "GIT_TERMINAL_PROMPT": "0",
        "CATENA_LAVORO": "1",          # scripts/passa.sh refuses: the machine hands over
        "MOTORE_CATENA": "locale",
        "CCACHE_BASEDIR": str(CATENE),
        "CCACHE_DIR": str(CATENE / "ccache"),
        "CCACHE_COMPILERCHECK": "content",
        # One clone per issue and agent: without the folder in the hash (-g puts
        # it there) a new clone finds in the cache what another one compiled.
        "CCACHE_NOHASHDIR": "1",
        # Codex adds LC_CTYPE to its commands, Claude does not: with it in the
        # hash neither finds what the other compiled. LC_ALL is the same.
        "CCACHE_SLOPPINESS": "locale",
        # Read by CMake when it configures a new build folder.
        "CMAKE_C_COMPILER_LAUNCHER": "ccache",
        "CMAKE_CXX_COMPILER_LAUNCHER": "ccache",
    })
    return env


# Added to the message when the clone still holds the work of an earlier attempt.
RIPRENDI = (
    "\n\nUn tentativo precedente di questo stesso lavoro si è interrotto prima di finire, e i suoi file sono "
    "ancora in questa cartella: modifiche non salvate, commit non pubblicati, o tutti e due. Non ricominciare "
    "da zero. Guarda git status, git diff HEAD e git log origin/{main}..HEAD, controlla che cosa manca "
    "rispetto alla scheda, aggiorna il ramo con origin/{main} se serve, e continua da lì.\n")


def lavoro_rimasto(clone: pathlib.Path, ramo: str | None, env: dict) -> bool:
    """Whether the clone holds unpublished work that the next attempt can go on from.

    With a branch (a pull request) only when the clone is on it and has every
    commit of origin: otherwise the published branch wins.
    """
    def git(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=clone, env=env, capture_output=True, text=True)

    if ramo:
        if git("symbolic-ref", "--quiet", "--short", "HEAD").stdout.strip() != ramo:
            return False
        if git("merge-base", "--is-ancestor", f"origin/{ramo}", "HEAD").returncode != 0:
            return False
    return bool(git("status", "--porcelain").stdout.strip()
                or git("rev-list", "--max-count=1", "HEAD", "--not", "--remotes").stdout.strip())


def prepare_clone(job: dict, env: dict) -> pathlib.Path:
    """The clone of the job, ready. Sets job["ripreso"] when it keeps earlier work."""
    agent = job["agente"]
    clone = pathlib.Path(job["clone"]).resolve()
    if CATENE / agent not in clone.parents:
        fail(f"clone fuori da {CATENE / agent}: {clone}")
    repo = job["repo"]
    if not REPO_RE.match(repo):
        fail(f"repository non valido: {repo!r}")
    main = job.get("ramo_principale") or "main"
    branch = job.get("ramo") or main
    if not BRANCH_RE.match(branch) or not BRANCH_RE.match(main) or ".." in branch:
        fail(f"ramo non valido: {branch!r}")
    if not (clone / ".git").exists():
        clone.parent.mkdir(parents=True, exist_ok=True)
        run(["git", "clone", "--quiet", f"https://github.com/{repo}.git", str(clone)], env=env)
    # Left by a git command killed with its job. The chain lock is held: no
    # other job works in this clone.
    (clone / ".git" / "index.lock").unlink(missing_ok=True)
    run(["git", "fetch", "--quiet", "--prune", "origin"], cwd=clone, env=env)
    if job.get("riprendi") and lavoro_rimasto(clone, job.get("ramo"), env):
        # The submodule too stays where the interrupted attempt had moved it.
        job["ripreso"] = True
        return clone
    # Leftovers of another job: commits stay in the reflog, the rest goes away.
    run(["git", "reset", "--quiet", "--hard"], cwd=clone, env=env)
    run(["git", "clean", "-qfdx", "-e", "build/"], cwd=clone, env=env)
    run(["git", "checkout", "--quiet", "-B", branch, f"origin/{branch}"], cwd=clone, env=env)
    if (clone / ".gitmodules").exists() and "third_party/solid-space" in (clone / ".gitmodules").read_text():
        run(["git", "submodule", "update", "--quiet", "--init", "third_party/solid-space"], cwd=clone, env=env)
    return clone


def pulisci(agent: str, adesso: float) -> list[str]:
    """Remove the build folders of the clones with no job for ORE_BUILD hours.

    A build of Tecnigrafo takes almost 4 GB and there is a clone per issue. The
    last job of a clone is the date of its FETCH_HEAD: prepare_clone fetches at
    every start. The clone stays; with ccache a new build takes minutes. Codex
    also builds in folders with a name of its own: they go away too.
    """
    tolte = []
    for clone in sorted((CATENE / agent).iterdir()):
        build, vecchia = clone / "build", clone / "build-da-togliere"
        if clone.is_symlink() or build.is_symlink() or vecchia.is_symlink():
            continue
        try:
            ultimo = (clone / ".git" / "FETCH_HEAD").stat().st_mtime
        except OSError:
            continue  # not a clone, or a clone being made now
        if adesso - ultimo < ORE_BUILD * 3600:
            continue
        # Leftover of a cleanup that was interrupted.
        shutil.rmtree(vecchia, ignore_errors=True)
        cartelle = ([build] if build.is_dir() else []) + build_altrove(clone)
        for cartella in cartelle:
            # Renamed first: a job that starts now finds no build, not half a build.
            cartella.rename(vecchia)
            shutil.rmtree(vecchia)
        if cartelle:
            tolte.append(clone.name)
    return tolte


def build_altrove(clone: pathlib.Path) -> list[pathlib.Path]:
    """The build folders of CMake outside ``build/``, whatever their name.

    Known by their CMakeCache.txt. A folder with a CMakeLists.txt holds sources,
    maybe of an interrupted job, and stays. Links are never followed.
    """
    trovate = []
    for radice, cartelle, file in os.walk(clone):
        qui = pathlib.Path(radice)
        if qui == clone:
            cartelle[:] = [c for c in cartelle if c not in (".git", "build")]
        elif "CMakeCache.txt" in file and "CMakeLists.txt" not in file:
            trovate.append(qui)
            cartelle.clear()
        elif len(qui.relative_to(clone).parts) >= PROFONDITA_BUILD:
            cartelle.clear()
    return trovate


def togli_home(base: pathlib.Path, adesso: float) -> None:
    """Remove the homes of the jobs that ended without removing theirs.

    avvia-agente makes one per job in ``base`` and systemd removes it when the
    job ends, unless the VM went down. After ORE_BUILD hours none is in use.
    """
    if not base.is_dir():
        return
    for home in base.iterdir():
        if not home.is_symlink() and adesso - home.stat().st_mtime >= ORE_BUILD * 3600:
            shutil.rmtree(home, ignore_errors=True)


def risorse(radice: pathlib.Path = pathlib.Path("/sys/fs/cgroup"),
            gruppo: pathlib.Path = pathlib.Path("/proc/self/cgroup")) -> dict:
    """Memory peak of this job (page cache included) and processes killed for memory."""
    try:
        cg = radice / gruppo.read_text(encoding="utf-8").strip().split(":", 2)[2].lstrip("/")
        eventi = dict(r.split() for r in (cg / "memory.events").read_text(encoding="utf-8").splitlines())
        return {"memoria_mb": int((cg / "memory.peak").read_text(encoding="utf-8")) // 2**20,
                "uccisi_memoria": int(eventi["oom_kill"])}
    except (OSError, ValueError, IndexError, KeyError):
        return {}


def version(cmd: list[str], env: dict) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=30).stdout
        return out.strip().splitlines()[0] if out.strip() else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def claude_argv(job: dict) -> list[str]:
    schema = json.dumps(json.loads(SCHEMA.read_text(encoding="utf-8")))
    argv = ["claude", "-p", "-",
            "--model", job["modello"], "--effort", job["impegno"],
            "--output-format", "stream-json", "--verbose",
            "--permission-mode", "dontAsk", "--allowedTools", CLAUDE_TOOLS,
            "--setting-sources", "user", "--settings", str(CLAUDE_SETTINGS),
            "--strict-mcp-config", "--json-schema", schema]
    if job.get("ripresa"):
        argv += ["--resume", job["ripresa"]]
    else:
        argv += ["--session-id", job["sessione"]]
    return argv


def codex_argv(job: dict, clone: pathlib.Path) -> list[str]:
    # Model on the command line, effort and sandbox in a profile file written
    # by installa ($CODEX_HOME/catena-<effort>.config.toml): -c is deprecated.
    profile = f"catena-{job['impegno']}"
    if not (CODEX_HOME / f"{profile}.config.toml").exists():
        fail(f"profilo di Codex mancante: {profile}")
    if job.get("ripresa"):
        return ["codex", "exec", "resume", job["ripresa"], "-m", job["modello"],
                "--json", "--output-schema", str(SCHEMA), "--ignore-rules", "-"]
    return ["codex", "exec", "-m", job["modello"], "-p", profile,
            "--sandbox", "workspace-write", "--json", "--output-schema", str(SCHEMA),
            "--ignore-rules", "-C", str(clone), "-"]


def _find_keys(obj, keys: set, out: dict) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in keys and isinstance(v, str) and v:
                out.setdefault(k, set()).add(v)
            else:
                _find_keys(v, keys, out)
    elif isinstance(obj, list):
        for v in obj:
            _find_keys(v, keys, out)


SINTETICO = "<synthetic>"


def read_log(agent: str, session: str) -> dict:
    """Model and effort recorded by the CLI for this session (P3)."""
    if agent == "claude":
        base = pathlib.Path(os.environ["HOME"]) / ".claude"
        files = list(base.glob(f"projects/**/{session}.jsonl")) if session else []
    else:
        base = CODEX_HOME / "sessions"
        files = [p for p in base.glob("**/*.jsonl") if session and session in p.name]
    found: dict[str, set] = {}
    for path in files:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if agent == "codex" and record.get("type") != "turn_context":
                continue
            _find_keys(record, {"model", "effort", "reasoning_effort", "model_reasoning_effort"}, found)
    efforts = set()
    for key in ("effort", "reasoning_effort", "model_reasoning_effort"):
        efforts |= found.get(key, set())
    # Claude writes its own error messages (API errors, quota) with the model
    # "<synthetic>": no model ran them, so they say nothing about P3.
    models = found.get("model", set()) - {SINTETICO}
    return {"letto": bool(files), "file": [str(p) for p in files],
            "modelli": sorted(models), "impegni": sorted(efforts)}


def main() -> int:
    agent = sys.argv[1] if len(sys.argv) > 1 else ""
    if agent not in ("claude", "codex"):
        fail("agente sconosciuto")
    utente = pwd.getpwuid(os.getuid())
    if utente.pw_name != f"agente-{agent}":
        fail("utente sbagliato per questo agente")
    if sys.argv[2:] == ["--pulizia"]:
        for nome in pulisci(agent, time.time()):
            print(nome)
        togli_home(pathlib.Path(utente.pw_dir) / "lavori", time.time())
        return 0
    token = sys.stdin.readline().strip()
    try:
        job = json.loads(sys.stdin.readline())
    except json.JSONDecodeError:
        fail("descrizione del lavoro non leggibile")
    if job.get("agente") != agent:
        fail("la descrizione è per un altro agente")
    if not MODEL_RE.match(job.get("modello", "")) or not UUID_RE.match(job.get("sessione", "")):
        fail("modello o sessione non validi")
    env = prepare_home(token)
    clone = prepare_clone(job, env)
    if job.get("ripreso"):
        emit("ripreso")
        job["prompt"] += RIPRENDI.format(main=job.get("ramo_principale") or "main")

    if agent == "claude":
        if not CLAUDE_TOKEN.exists():
            fail("token di Claude mancante: lancia claude setup-token (installa, passo accessi)")
        env["CLAUDE_CODE_OAUTH_TOKEN"] = CLAUDE_TOKEN.read_text(encoding="utf-8").strip()
        emit("versione", versione="Claude Code " + version(["claude", "--version"], env))
        argv = claude_argv(job)
    else:
        env["CODEX_HOME"] = str(CODEX_HOME)
        emit("versione", versione=version(["codex", "--version"], env))
        argv = codex_argv(job, clone)

    session = job.get("ripresa") or job["sessione"]
    proc = subprocess.Popen(argv, cwd=clone, env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    assert proc.stdin and proc.stdout
    proc.stdin.write(job["prompt"])
    proc.stdin.close()
    for line in proc.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        if agent == "codex" and '"thread.started"' in line:
            try:
                session = json.loads(line).get("thread_id") or session
            except json.JSONDecodeError:
                pass
    code = proc.wait()
    emit("registro", sessione=session, **read_log(agent, session))
    emit("risorse", **risorse())
    emit("uscita", codice=code)
    return 0 if code == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
