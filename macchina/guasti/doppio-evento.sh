#!/usr/bin/env bash
# Two identical events (F2): the same job sent twice, one second apart. The
# machine must run it once (the second finds the marker and says "già fatto").
#   doppio-evento.sh <issue> <pr|-> <ruolo> <giro> <agente>
# Uses the owner's gh login (or GH_TOKEN) to reach the private repository.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
dispatch="${DISPATCH:-$here/../../scripts/dispatch.sh}"
[ -x "$dispatch" ] || dispatch="$(git rev-parse --show-toplevel 2>/dev/null)/scripts/dispatch.sh"
bash "$dispatch" "$@" "prova F2: evento doppio (1)"
sleep 1
bash "$dispatch" "$@" "prova F2: evento doppio (2)"
