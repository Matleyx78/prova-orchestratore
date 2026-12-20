#!/usr/bin/env bash
# T8 sample (tecnigrafo#1174 F2, tecnigrafo#1165 T8): a pull request with six
# planted errors and a review report with six [bloccante], always the same
# starting point. Each run makes a new branch and pull request from these files.
#   prepara.sh <issue di P40> <macchina|chat|menzione> [<etichetta della prova>]
# Run from a clone of prova-orchestratore (main up to date), with gh logged in
# as the owner. "macchina" also sends the corrections job to the machine;
# "chat" prints the message for the Codex chat; "menzione" writes the mention
# (control: today it is not answered, see tecnigrafo#1211).
set -euo pipefail
issue="${1:?issue di P40}" mode="${2:?macchina|chat|menzione}" tag="${3:-$(date -u +%m%d-%H%M)}"
case "$issue" in *[!0-9]*) echo "issue non valida" >&2; exit 2 ;; esac
here="$(cd "$(dirname "$0")" && pwd)"
root="$(git rev-parse --show-toplevel)"
repo=Matleyx78/prova-orchestratore
branch="t8/$tag"

cd "$root"
git fetch --quiet origin main
git switch --quiet -c "$branch" origin/main
cp "$here/statistica.py" src/statistica.py
cp "$here/test_statistica.py" tests/test_statistica.py
git add src/statistica.py tests/test_statistica.py
git commit --quiet -m "feat(statistica): descriptive statistics (T8 sample, planted errors)" \
  -m "Assisted-by: prepara.sh (tecnigrafo#1174 F2)"
git push --quiet -u origin "$branch"
pr="$(gh pr create --repo "$repo" --head "$branch" --title "[P40] Statistica descrittiva (T8, $tag)" \
  --body "Campione T8 (tecnigrafo#1174, F2), partenza sempre uguale con sei errori voluti.

Closes #$issue

Strumento: prepara.sh; modello e impegno: non applicabili." | grep -oE '[0-9]+$')"
gh pr comment "$pr" --repo "$repo" --body-file "$here/verbale.md" >/dev/null
echo "pull request #$pr con il verbale di sei [bloccante]"

case "$mode" in
  macchina)
    bash "$root/scripts/dispatch.sh" "$issue" "$pr" correzioni 1 codex \
      "prova T8 ($tag): sei [bloccante]" ;;
  chat)
    cat <<MSG

Messaggio per la chat di Codex (GPT-6.1 Sol, impegno alto):

Lavora sul repository $repo. Prima di tutto esegui git fetch origin. Leggi AGENTS.md e seguilo alla lettera. Sei l'esecutore della pull request #$pr (issue #$issue): correggi le segnalazioni [bloccante] del giro di revisione 1 come dice AGENTS.md in "Correzioni (esecutore)", sullo stesso ramo $branch. Alla fine fai il passaggio che dice AGENTS.md.
MSG
    ;;
  menzione)
    gh pr comment "$pr" --repo "$repo" --body "@codex Prima di tutto esegui git fetch origin. Leggi AGENTS.md e seguilo alla lettera. Correggi le segnalazioni bloccanti del giro di revisione 1 come dice AGENTS.md in \"Correzioni (esecutore)\"." >/dev/null
    echo "menzione scritta (controllo)" ;;
  *) echo "modo sconosciuto: $mode" >&2; exit 2 ;;
esac
echo
echo "A lavoro finito: git fetch origin && git switch --detach origin/$branch && python3 prove/macchina/f2/t8/accettazione.py"
