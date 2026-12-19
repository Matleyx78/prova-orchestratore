#!/usr/bin/env bash
# Create the labels and the test issues described in prove/issue/*.md, or in
# another folder of prove/ (for example prove/macchina/f1).
# Each file starts with "etichetta: <label>[, <label>…]" and "titolo: <title>",
# then a blank line and the issue body. In the body, {{TAG}} becomes the
# number of the issue whose title starts with "[TAG]", created earlier in the
# same folder (files are read in name order). Issues whose title already
# exists are skipped (their number is still used for {{TAG}}).
# Usage: scripts/apri-prove.sh [folder]
set -euo pipefail

repo="Matleyx78/prova-orchestratore"
dir="$(cd "$(dirname "$0")/.." && pwd)/${1:-prove/issue}"
[ -d "$dir" ] || { echo "cartella inesistente: $dir" >&2; exit 2; }

make_label() {
  gh api "repos/$repo/labels" -f name="$1" -f color="$2" -f description="$3" \
    --silent 2>/dev/null && echo "label created: $1" || echo "label exists: $1"
}

make_label "agente:claude" "d97757" "Issue assegnata a Claude"
make_label "agente:codex" "10a37f" "Issue assegnata a Codex"
make_label "AA-Presa in carico" "fbca04" "Un agente ci sta lavorando"
make_label "pacchetto" "0e8a16" "Codice e test"
make_label "riferimenti" "5319e7" "Casi di riferimento"
make_label "facile" "c2e0c6" "Difficoltà facile"
make_label "media" "fef2c0" "Difficoltà media"
make_label "impegnativa" "f9d0c4" "Difficoltà impegnativa"
make_label "pronta" "0e8a16" "Pronta da unire"
make_label "decisione" "d93f0b" "Serve una decisione del responsabile"
make_label "ferma" "b60205" "Catena ferma"
make_label "macchina" "1d76db" "Prova della macchina della catena (tecnigrafo#1174)"

declare -A numbers=()
while IFS=$'\t' read -r number title; do
  tag="$(sed -nE 's/^\[([^]]+)\].*/\1/p' <<<"$title")"
  [ -n "$tag" ] && numbers["$tag"]="$number"
done < <(gh api --paginate "repos/$repo/issues?state=all&per_page=100" --jq '.[] | [.number, .title] | @tsv')

for file in "$dir"/*.md; do
  labels="$(sed -n 's/^etichetta: //p' "$file" | head -n 1)"
  title="$(sed -n 's/^titolo: //p' "$file" | head -n 1)"
  body="$(sed '1,3d' "$file")"
  tag="$(sed -nE 's/^\[([^]]+)\].*/\1/p' <<<"$title")"
  if [ -n "$tag" ] && [ -n "${numbers[$tag]:-}" ]; then
    echo "issue exists: #${numbers[$tag]} $title"
    continue
  fi
  for t in "${!numbers[@]}"; do
    body="${body//\{\{$t\}\}/${numbers[$t]}}"
  done
  if grep -q '{{[^}]*}}' <<<"$body"; then
    echo "riferimento non risolto in $file: $(grep -o '{{[^}]*}}' <<<"$body" | head -n 1)" >&2
    exit 1
  fi
  args=()
  IFS=',' read -ra parts <<<"$labels"
  for l in "${parts[@]}"; do
    l="$(xargs <<<"$l")"
    [ -n "$l" ] && args+=(-f "labels[]=$l")
  done
  created="$(gh api "repos/$repo/issues" -f title="$title" -f body="$body" "${args[@]}" \
    --jq '(.number|tostring) + "\t" + .title')"
  echo "issue #${created%%$'\t'*}: $title"
  [ -n "$tag" ] && numbers["$tag"]="${created%%$'\t'*}"
done
