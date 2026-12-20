#!/usr/bin/env bash
# Full disk (F2): fill /srv/catene until less than the minimum is free, or empty it.
#   sudo disco-pieno.sh on [<gb liberi da lasciare>]   (default 2)
#   sudo disco-pieno.sh off
set -euo pipefail
fill=/srv/catene/.riempimento
case "${1:-}" in
  on)
    leave="${2:-2}"
    free_gb="$(df --output=avail -BG /srv/catene | tail -n 1 | tr -dc 0-9)"
    size=$(( free_gb - leave ))
    [ "$size" -gt 0 ] || { echo "già sotto i $leave GB liberi"; exit 0; }
    fallocate -l "${size}G" "$fill"
    df -h /srv/catene ;;
  off)
    rm -f "$fill"
    df -h /srv/catene ;;
  *) sed -n '2,4p' "$0"; exit 2 ;;
esac
