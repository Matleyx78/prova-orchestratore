#!/usr/bin/env bash
# Create the labels and the test issues described in prove/issue/*.md, or in
# another folder of prove/ (for example prove/macchina/f1).
# Each file starts with "etichetta: <label>[, <label>…]" and "titolo: <title>",
# then a blank line and the issue body. In the body, {{TAG}} becomes the
# number of the issue whose title starts with "[TAG]", created earlier in the
# same folder (files are read in name order). An issue is skipped only if one
# with the identical title exists (its number is still used for {{TAG}}). If
# the tag exists with a different title, nothing is created: two issues with
# the same tag would hide one another ([P30] and [P31] behind the T9 probes,
# renamed by hand in #69 and #70). Pull requests are not looked at.
# Usage: scripts/apri-prove.sh [folder]
# Environment: GITHUB_REPOSITORY=owner/name to create them in another repository
# of the machine; NUMERI="TAG=N TAG=N" for the {{TAG}} of issues that live in
# another repository.
set -euo pipefail

repo="${GITHUB_REPOSITORY:-Matleyx78/prova-orchestratore}"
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

declare -A numbers=() tag_title=() by_title=() twice=()
while IFS=$'\t' read -r number title; do
  by_title["$title"]="$number"
  tag="$(sed -nE 's/^\[([^]]+)\].*/\1/p' <<<"$title")"
  [ -n "$tag" ] || continue
  if [ -n "${tag_title[$tag]:-}" ] && [ "${tag_title[$tag]}" != "$title" ]; then
    twice["$tag"]=1
  fi
  numbers["$tag"]="$number"
  tag_title["$tag"]="$title"
done < <(gh api --paginate "repos/$repo/issues?state=all&per_page=100" \
  --jq '.[] | select(has("pull_request") | not) | [.number, .title] | @tsv')

for pair in ${NUMERI:-}; do
  [[ "$pair" =~ ^([A-Za-z0-9]+)=([0-9]+)$ ]] || { echo "NUMERI non valido: $pair" >&2; exit 2; }
  numbers["${BASH_REMATCH[1]}"]="${BASH_REMATCH[2]}"
done

# Check every file before creating anything.
errors=0
for file in "$dir"/*.md; do
  title="$(sed -n 's/^titolo: //p' "$file" | head -n 1)"
  tag="$(sed -nE 's/^\[([^]]+)\].*/\1/p' <<<"$title")"
  if [ -n "$tag" ] && [ -z "${by_title[$title]:-}" ] && [ -n "${numbers[$tag]:-}" ]; then
    echo "$file: il tag [$tag] c'è già nella #${numbers[$tag]} con un altro titolo:" \
      "«${tag_title[$tag]}» invece di «$title»" >&2
    errors=1
  fi
done
[ "$errors" = 0 ] || { echo "nessuna issue creata: rinomina le issue o i file, poi rilancia" >&2; exit 1; }

for file in "$dir"/*.md; do
  labels="$(sed -n 's/^etichetta: //p' "$file" | head -n 1)"
  title="$(sed -n 's/^titolo: //p' "$file" | head -n 1)"
  body="$(sed '1,3d' "$file")"
  tag="$(sed -nE 's/^\[([^]]+)\].*/\1/p' <<<"$title")"
  if [ -n "${by_title[$title]:-}" ]; then
    echo "issue exists: #${by_title[$title]} $title"
    if [ -n "$tag" ]; then
      numbers["$tag"]="${by_title[$title]}"
      unset 'twice[$tag]'
    fi
    continue
  fi
  for t in "${!numbers[@]}"; do
    if [ -n "${twice[$t]:-}" ] && grep -qF "{{$t}}" <<<"$body"; then
      echo "riferimento ambiguo in $file: {{$t}} (più issue con il tag [$t] e titoli diversi)" >&2
      exit 1
    fi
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
  if [ -n "$tag" ]; then
    numbers["$tag"]="${created%%$'\t'*}"
    unset 'twice[$tag]'
  fi
done
