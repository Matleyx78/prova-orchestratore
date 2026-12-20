#!/usr/bin/env bash
# Check the timers of installa on a throwaway machine (the CI runner): salute
# every 30 minutes and riepilogo at 7 and 19 Rome time run on the VM as the
# supervisor, not on GitHub's cron; a second run of installa keeps them so.
# Creates the users and folders of the machine: never run it on the VM.
#   sudo bash macchina/tests/installa-timer.sh
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=../installa
. "$here/installa"
set -euo pipefail
# Sourced, installa takes its folder from $0 (this test): point it to macchina/.
# shellcheck disable=SC2034
HERE="$here"
cd /
fail=0
ok() { echo "ok  $*"; }
no() { echo "NO  $*"; fail=1; }

users >/dev/null
code >/dev/null
timers >/dev/null
timers >/dev/null   # a second run changes nothing

d=/etc/systemd/system
for t in salute riepilogo; do
  if systemctl is-enabled --quiet "macchina-$t.timer"; then ok "macchina-$t.timer abilitato"
  else no "macchina-$t.timer non abilitato"; fi
  if systemctl is-active --quiet "macchina-$t.timer"; then ok "macchina-$t.timer attivo"
  else no "macchina-$t.timer non attivo"; fi
  grep -qx 'User=supervisore' "$d/macchina-$t.service" || no "macchina-$t.service non gira come supervisore"
  grep -qx "ExecStart=/srv/macchina/bin/supervisore $t" "$d/macchina-$t.service" \
    || no "macchina-$t.service non chiama «supervisore $t»"
  if systemd-analyze verify "$d/macchina-$t.timer" "$d/macchina-$t.service"; then ok "macchina-$t: unità valide"
  else no "macchina-$t: unità non valide"; fi
done
# Salute every 30 minutes, riepilogo at 7:02 and 19:02 in Rome (also in summer).
grep -qx 'OnCalendar=\*-\*-\* \*:11,41:00' "$d/macchina-salute.timer" || no "salute non ogni 30 minuti"
grep -qx 'OnCalendar=\*-\*-\* 07,19:02:00 Europe/Rome' "$d/macchina-riepilogo.timer" \
  || no "riepilogo non alle 7 e alle 19 di Roma"
summer="$(TZ=UTC systemd-analyze calendar --base-time='2027-07-01 00:00:00 UTC' \
  '*-*-* 07,19:02:00 Europe/Rome' | sed -n 's/.*Next elapse: //p')"
case "$summer" in *"05:02:00 UTC"*) ok "riepilogo d'estate alle 7:02 di Roma" ;;
  *) no "riepilogo d'estate: $summer" ;; esac
exit "$fail"
