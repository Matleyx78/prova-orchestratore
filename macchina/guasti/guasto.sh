#!/usr/bin/env bash
# Switch a fault point of the supervisor on or off (F2, docs/macchina/F2-GUASTI.md).
#   sudo guasto.sh on <nome>    the next jobs stop at that point (once per job)
#   sudo guasto.sh off          every fault off
#   guasto.sh elenco            the fault points
set -euo pipefail
file=/etc/macchina/guasti
case "${1:-}" in
  on)
    name="${2:?nome del guasto}"
    grep -qx "$name" <(python3 -c 'import sys; sys.path.insert(0, "/srv/macchina/codice"); from supervisore import guasti; print("\n".join(guasti.PUNTI))') \
      || { echo "guasto sconosciuto: $name (guasto.sh elenco)" >&2; exit 2; }
    grep -qx "$name" "$file" 2>/dev/null || echo "$name" >> "$file"
    echo "acceso: $name" ;;
  off)
    : > "$file"
    echo "tutti spenti" ;;
  elenco)
    python3 -c 'import sys; sys.path.insert(0, "/srv/macchina/codice"); from supervisore import guasti
for k, v in guasti.PUNTI.items(): print(f"{k:24} {v}")' ;;
  *)
    sed -n '2,5p' "$0"; exit 2 ;;
esac
