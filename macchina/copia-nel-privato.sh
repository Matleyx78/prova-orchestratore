#!/usr/bin/env bash
# Copy the machine into a clone of the private repository (tecnigrafo#1174,
# D1): the code at the root, the workflows in .github/workflows. The private
# repository is the only one with the self-hosted runners.
#   macchina/copia-nel-privato.sh <cartella del clone di macchina-catena>
# Then: cd <cartella> && git add -A && git commit && git push.
set -euo pipefail
dest="${1:?cartella del clone del repository privato}"
[ -d "$dest/.git" ] || { echo "$dest non è un clone git" >&2; exit 2; }
here="$(cd "$(dirname "$0")" && pwd)"
for item in supervisore schema impostazioni bin sonde guasti tests installa \
            modelli.toml macchina.toml README.md copia-nel-privato.sh; do
  rm -rf "${dest:?}/$item"
  cp -R "$here/$item" "$dest/$item"
done
find "$dest" -name __pycache__ -prune -exec rm -rf {} +
mkdir -p "$dest/.github/workflows"
cp "$here"/workflows/*.yml "$dest/.github/workflows/"
git -C "$here" rev-parse HEAD > "$dest/ORIGINE" 2>/dev/null || true
echo "copiato in $dest (origine: prova-orchestratore $(cat "$dest/ORIGINE" 2>/dev/null | cut -c1-7))"
echo "ora: cd $dest && git add -A && git commit -m 'feat: machine of the chain' && git push"
