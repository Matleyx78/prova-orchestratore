#!/usr/bin/env bash
# Check the outbound filter that installa writes (/etc/nftables.d/macchina.nft):
# for a few sets of allowed addresses the file must be accepted by `nft -c`
# and hold the expected rules. Needs nft and CAP_NET_ADMIN (root in CI).
#   sudo bash macchina/tests/installa-nft.sh
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=../installa
. "$here/installa"
set -euo pipefail  # installa sets the same, kept explicit for the tests
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
fail=0

check() {  # check <name> <allowed addresses> <expected substring>…
  local name="$1" allow="$2" file="$tmp/$1.nft"
  shift 2
  nft_rules "$allow" > "$file"
  if ! nft -c -f "$file"; then
    echo "NO  $name: nft rifiuta il file"; sed -n '1,40p' "$file"; fail=1; return
  fi
  for want in "$@"; do
    if ! grep -qF -- "$want" "$file"; then
      echo "NO  $name: manca «$want»"; fail=1; return
    fi
  done
  echo "ok  $name"
}

check gateway-e-due-dns "192.0.2.1, 198.51.100.53, 203.0.113.53" \
  "ip daddr { 192.0.2.1, 198.51.100.53, 203.0.113.53 } accept" \
  "ip6 daddr fe80::/10 meta l4proto != ipv6-icmp counter drop" \
  "ip6 daddr ff00::/8 meta l4proto != ipv6-icmp counter drop" \
  "ip daddr 224.0.0.0/4 counter drop"
check solo-gateway "192.0.2.1" "ip daddr { 192.0.2.1 } accept"
check nessun-indirizzo "" "ip6 daddr fc00::/7 counter drop"
if grep -q "accept}" <<<"$(nft_rules "")"; then echo "NO  nessun-indirizzo: graffa sbagliata"; fail=1; fi

# The old form must keep failing, so the test really checks the syntax.
printf 'table inet x {\n chain c { type filter hook output priority 0;\n ip daddr { 192.0.2.1  accept}\n }\n}\n' > "$tmp/vecchio.nft"
if nft -c -f "$tmp/vecchio.nft" 2>/dev/null; then echo "NO  il controllo non vede l'errore di sintassi"; fail=1
else echo "ok  la forma vecchia resta rifiutata"; fi
exit "$fail"
