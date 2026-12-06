#!/usr/bin/env bash
# Ask the owner to start Codex from the chat instead of mentioning it: the
# mention starts Codex with the default model, the chat lets the owner choose
# model and effort (tecnigrafo#1143, proposal 1; tecnigrafo#1165, T7).
# Adds the label "avvia-da-chat" to the issue or pull request and writes a
# comment with the message to paste in the Codex chat. Never writes a mention.
# Usage: scripts/da-chat.sh <issue-or-pr> <reason> <task text>
# Environment: CHAT_MODELLO (default "GPT-6.1 Sol"), CHAT_IMPEGNO (default "alto").
set -euo pipefail

repo="Matleyx78/prova-orchestratore"
number="${1:-}" reason="${2:-}" task="${3:-}"
case "$number" in ''|*[!0-9]*) echo "usage: $0 <issue-or-pr> <reason> <task text>" >&2; exit 2;; esac
[ -n "$reason" ] && [ -n "$task" ] || { echo "usage: $0 <issue-or-pr> <reason> <task text>" >&2; exit 2; }

model="${CHAT_MODELLO:-GPT-6.1 Sol}"
effort="${CHAT_IMPEGNO:-alto}"
token="${GH_TOKEN_UTENTE:-${GH_TOKEN:-}}"
[ -n "$token" ] || { echo "neither GH_TOKEN_UTENTE nor GH_TOKEN is set" >&2; exit 1; }

# A pull request also names its branch, so the chat starts on the right one.
where="issue #$number"
# On an issue the call fails (404) and gh prints the error on stdout: use the
# output only when the call succeeds.
if branch="$(GH_TOKEN="$token" gh api "repos/$repo/pulls/$number" --jq '.head.ref' 2>/dev/null)" \
    && [ -n "$branch" ]; then
  where="pull request #$number (ramo \`$branch\`)"
fi

message="Repository $repo, $where. Prima di tutto esegui git fetch origin. Leggi AGENTS.md e seguilo alla lettera. $task Sei stato avviato dalla chat con $model, impegno $effort: scrivili così nella pull request e nei commenti. Quando prendi in carico togli l'etichetta avvia-da-chat."

body="**Da avviare dalla chat di Codex** (etichetta \`avvia-da-chat\`): $reason.

Apri la chat di Codex con **$model, impegno $effort**, sul repository \`$repo\`, e incolla:

~~~text
$message
~~~

La catena riprende da sola dopo: il passaggio finale lo fa Codex come dice AGENTS.md."

GH_TOKEN="$token" gh api "repos/$repo/issues/$number/labels" -f "labels[]=avvia-da-chat" --silent
GH_TOKEN="$token" gh api "repos/$repo/issues/$number/comments" -f body="$body" --jq '.html_url'
