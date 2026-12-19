#!/usr/bin/env bash
# Network partition with the VM alive (F2): drop the traffic to GitHub for N
# minutes, then restore it by itself. The agents may still be working.
#   sudo rete-github.sh <minuti>
set -euo pipefail
minutes="${1:?minuti}"
case "$minutes" in *[!0-9]*) echo "minuti non validi" >&2; exit 2 ;; esac
ranges="$(curl -fsSL https://api.github.com/meta | jq -r '[.web[], .api[], .git[]] | map(select(contains(":") | not)) | unique | join(", ")')"
nft add table inet guasto
nft add chain inet guasto uscita '{ type filter hook output priority -10; policy accept; }'
nft add rule inet guasto uscita ip daddr "{ $ranges }" drop
echo "GitHub irraggiungibile per $minutes minuti ($(date -u +%T) UTC)"
systemd-run --quiet --on-active="${minutes}m" --unit=guasto-rete-fine nft delete table inet guasto
echo "si ripristina da solo; per farlo subito: sudo nft delete table inet guasto"
