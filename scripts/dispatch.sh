#!/usr/bin/env bash
# Send a job to the machine of the chain (tecnigrafo#1174, 4.4, modalità
# `locale`): a repository_dispatch "lavoro" to the private repository.
# Never writes a mention.
# Usage: scripts/dispatch.sh <issue> <pr|-> <ruolo> <giro> <agente> <motivo> [opzioni-json]
# Environment: GITHUB_REPOSITORY (repository of the issue: set by Actions, by
# hand only for another repository served by the machine); MACCHINA_REPO
# (default Matleyx78/macchina-catena); the token is
# MACCHINA_DISPATCH_TOKEN, or else GH_TOKEN_UTENTE / GH_TOKEN (the owner's).
set -euo pipefail

repo="${GITHUB_REPOSITORY:-Matleyx78/prova-orchestratore}"
privato="${MACCHINA_REPO:-Matleyx78/macchina-catena}"
issue="${1:-}" pr="${2:-}" ruolo="${3:-}" giro="${4:-}" agente="${5:-}" motivo="${6:-}" opzioni="${7:-}"
[ -n "$opzioni" ] || opzioni='{}'
usage() { echo "usage: $0 <issue> <pr|-> <ruolo> <giro> <agente> <motivo> [opzioni-json]" >&2; exit 2; }
case "$issue" in ''|*[!0-9]*) usage ;; esac
case "$giro" in ''|*[!0-9]*) usage ;; esac
case "$pr" in -|'') pr=null ;; *[!0-9]*) usage ;; esac
case "$agente" in claude|codex) ;; *) usage ;; esac
case "$ruolo" in esecuzione|revisione|correzioni|correzioni-ci|analisi|ripresa|smistamento) ;; *) usage ;; esac

token="${MACCHINA_DISPATCH_TOKEN:-${GH_TOKEN_UTENTE:-${GH_TOKEN:-}}}"
[ -n "$token" ] || { echo "nessun token per mandare l'evento alla macchina" >&2; exit 1; }

payload="$(jq -n --arg repo "$repo" --argjson issue "$issue" --argjson pr "$pr" \
  --arg ruolo "$ruolo" --argjson giro "$giro" --arg agente "$agente" --arg motivo "$motivo" \
  --argjson opzioni "$opzioni" \
  '{event_type: "lavoro", client_payload: {repo: $repo, issue: $issue, pr: $pr, ruolo: $ruolo,
    giro: $giro, agente: $agente, sha: null, motivo: $motivo, opzioni: $opzioni}}')"
printf '%s' "$payload" | GH_TOKEN="$token" gh api "repos/$privato/dispatches" --input - --silent
echo "lavoro mandato alla macchina: $repo#$issue $ruolo giro $giro ($agente)"
