#!/usr/bin/env bash
# Check the AppArmor profile that installa writes for the sandbox of Codex
# (bwrap inside the npm package): apparmor_parser must accept it without
# loading it, and must still refuse a broken copy (so the check is real).
#   bash macchina/tests/installa-apparmor.sh        (no root needed)
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=../installa
. "$here/installa"
set -euo pipefail
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
fail=0
codex_bwrap_profile > "$tmp/profilo"
if apparmor_parser -Q -K -T "$tmp/profilo"; then echo "ok  profilo accettato"
else echo "NO  apparmor_parser rifiuta il profilo"; fail=1; fi
for want in "userns," "flags=(unconfined)" "/usr/local/lib/node_modules/@openai/codex/**/codex-resources/bwrap"; do
  grep -qF -- "$want" "$tmp/profilo" || { echo "NO  manca «$want»"; fail=1; }
done
sed 's/userns,/usernz,/' "$tmp/profilo" > "$tmp/rotto"
if apparmor_parser -Q -K -T "$tmp/rotto" 2>/dev/null; then echo "NO  il controllo non vede l'errore"; fail=1
else echo "ok  un profilo rotto resta rifiutato"; fi
# The vendored bwrap must match the glob of the profile (layout of the pinned Codex).
if [ -d /usr/local/lib/node_modules/@openai/codex ]; then
  found="$(find /usr/local/lib/node_modules/@openai/codex -path '*/codex-resources/bwrap' | head -1)"
  if [ -n "$found" ]; then echo "ok  bwrap di Codex: $found"; else echo "NO  bwrap di Codex non trovato"; fail=1; fi
fi
exit "$fail"
