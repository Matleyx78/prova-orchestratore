#!/usr/bin/env bash
# Start (or resume) the work on an issue, writing the mention as the owner.
# The agent is the one of the issue's "agente:" label.
# Usage: scripts/avvia.sh <issue-number> <reason>
# GITHUB_REPOSITORY=owner/name for an issue of another repository of the machine.
set -euo pipefail

repo="${GITHUB_REPOSITORY:-Matleyx78/prova-orchestratore}"
issue="${1:-}" reason="${2:-}"
case "$issue" in ''|*[!0-9]*) echo "usage: $0 <issue-number> <reason>" >&2; exit 2;; esac

token="${GH_TOKEN_UTENTE:-${GH_TOKEN:-}}"
[ -n "$token" ] || { echo "neither GH_TOKEN_UTENTE nor GH_TOKEN is set" >&2; exit 1; }

agent="$(gh api "repos/$repo/issues/$issue" --jq '[.labels[].name|select(startswith("agente:"))][0] // "" | sub("agente:";"")')"
case "$agent" in
  claude) prefix="@claude [modello: opus] [impegno: medio]" ;;
  codex) prefix="@codex Prima di tutto esegui git fetch origin." ;;
  *) echo "issue #$issue has no agente: label" >&2; exit 1 ;;
esac

labels="$(gh api "repos/$repo/issues/$issue/labels" --jq '.[].name')"

# Dependencies (tecnigrafo#1174, G19): an issue that waits for another one, or
# for its submodule line, is not started. A failed read is not a "yes".
status=0
waits="$(GH_TOKEN="$token" python3 "$(dirname "$0")/dipendenze.py" --pronta "$issue")" || status=$?
case "$status" in
  0) ;;
  1) printf 'issue #%s not started, it waits:\n%s\n' "$issue" "$waits"; exit 0 ;;
  *) echo "issue #$issue not started: dependencies not read" >&2; exit 1 ;;
esac

# Machine of the chain (tecnigrafo#1174): with MOTORE_CATENA=locale the start
# is a repository_dispatch for the machine, never a mention. RIAVVIO=1 asks
# for a new attempt of a job that stopped (after removing `ferma`).
if [ "${CATENA_LAVORO:-}" = 1 ]; then
  echo "avviato dalla macchina: gli avvii li fa la macchina, niente da fare" >&2
  exit 0
fi
motore="${MOTORE_CATENA:-$(GH_TOKEN="$token" gh api "repos/$repo/actions/variables/MOTORE_CATENA" \
  --jq .value 2>/dev/null || echo github)}"
if [ "$motore" = locale ]; then
  ruolo=esecuzione
  opzioni='{}'
  if grep -qx decisione <<<"$labels"; then
    ruolo=ripresa
    opzioni="{\"id\": \"$issue-ripresa-$(date -u +%s)\"}"
  elif [ -n "${DOPO_PR:-}" ]; then
    # Started by a merge: a package that stopped for a correction of the
    # specs starts again, once per merged pull request.
    opzioni="{\"dopo\": $DOPO_PR}"
  fi
  if [ "${RIAVVIO:-}" = 1 ]; then
    opzioni="$(jq -c '. + {riavvio: 1}' <<<"$opzioni")"
  fi
  exec bash "$(dirname "$0")/dispatch.sh" "$issue" - "$ruolo" 0 "$agent" "$reason" "$opzioni"
fi

# A resumed issue is no longer waiting for a decision.
gh api -X DELETE "repos/$repo/issues/$issue/labels/decisione" >/dev/null 2>&1 || true

# Hard work for Codex starts from the chat, where the owner chooses model and
# effort (tecnigrafo#1143, proposal 1): an impegnativa issue, or a resumption
# after a decision.
if [ "$agent" = codex ]; then
  why=""
  if [ "${AVVIA_DA_CHAT:-}" = 1 ]; then
    why="richiesto con AVVIA_DA_CHAT=1"
  elif grep -qx impegnativa <<<"$labels"; then
    why="la issue è impegnativa"
  elif grep -qx decisione <<<"$labels"; then
    why="ripresa dopo una decisione"
  fi
  if [ -n "$why" ]; then
    GH_TOKEN_UTENTE="$token" exec bash "$(dirname "$0")/da-chat.sh" "$issue" "$why ($reason)" \
      "$reason Realizza questa issue, o riprendila da dove si era fermata."
  fi
fi

body="$prefix Leggi AGENTS.md e seguilo alla lettera. $reason Realizza questa issue, o riprendila da dove si era fermata."
GH_TOKEN="$token" gh api "repos/$repo/issues/$issue/comments" -f body="$body" --jq '.html_url'
