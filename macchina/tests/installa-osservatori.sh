#!/usr/bin/env bash
# Check the group osservatori of installa on a throwaway machine (the CI
# runner): it reads logs, state and local configuration, never a token, never
# writes, may run `accessi stato` only; and a second run of installa keeps it so.
# Creates the users and folders of the machine: never run it on the VM.
#   sudo bash macchina/tests/installa-osservatori.sh
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=../installa
. "$here/installa"
set -euo pipefail
# Sourced, installa takes its folder from $0 (this test): point it to macchina/.
# shellcheck disable=SC2034
HERE="$here"
# users() closes /home/runner (the CI user): commands as other users start from /.
cd /
fail=0
ok() { echo "ok  $*"; }
no() { echo "NO  $*"; fail=1; }

users >/dev/null
# As an older installa left them: no group, files of the supervisor 644.
install -d -m 750 -o supervisore -g supervisore /var/lib/macchina /var/log/macchina
runuser -u supervisore -- bash -c 'umask 022; echo "{}" > /var/lib/macchina/quota.json'
(umask 022; echo "| sonda |" > /var/log/macchina/sonde-vecchia.md)
printf 'finto\n' > /etc/macchina/github-supervisore
chown root:supervisore /etc/macchina/github-supervisore
chmod 640 /etc/macchina/github-supervisore
install -m 600 -o agente-claude -g agente-claude /dev/null /var/lib/agente-claude/token

osservatori >/dev/null
code >/dev/null
sudoers >/dev/null
# A second run: install -d resets the modes, osservatori sets them again.
users >/dev/null
osservatori >/dev/null

# New files after installa: the supervisor (umask of bin/supervisore) and the
# probes as root (umask of sonde.py), also in a new subfolder.
grep -q '^umask 027$' /srv/macchina/bin/supervisore || no "bin/supervisore senza umask 027"
grep -q 'os.umask(0o027)' /srv/macchina/codice/sonde/sonde.py || no "sonde.py senza umask 027"
runuser -u supervisore -- bash -c 'umask 027; echo "{}" > /var/lib/macchina/salute.json
  mkdir -p /var/log/macchina/sotto; echo x > /var/log/macchina/sotto/lavoro.jsonl
  echo x > /run/macchina/catena.lock'
(umask 027; echo "| sonda |" > /var/log/macchina/sonde-nuova.md)

gid="$(getent group osservatori | cut -d: -f3)"
come() { setpriv --reuid=65534 --regid="$gid" --groups="$gid" -- "$@" 2>/dev/null; }
estraneo() { setpriv --reuid=65534 --regid=65534 --clear-groups -- "$@" 2>/dev/null; }

for f in /var/lib/macchina/quota.json /var/lib/macchina/salute.json /var/log/macchina/sonde-vecchia.md \
         /var/log/macchina/sonde-nuova.md /var/log/macchina/sotto/lavoro.jsonl /run/macchina/catena.lock \
         /etc/macchina/macchina.toml; do
  if come cat "$f" >/dev/null; then ok "legge $f"; else no "non legge $f"; fi
  if estraneo cat "$f" >/dev/null; then no "chi non è nel gruppo legge $f"; fi
done
for d in /var/lib/macchina /var/log/macchina /var/log/macchina/sotto /run/macchina; do
  if come ls "$d" >/dev/null; then ok "elenca $d"; else no "non elenca $d"; fi
  if come test -w "$d"; then no "scrive in $d"; fi
  [ "$(stat -c %G "$d")" = osservatori ] || no "$d non è del gruppo osservatori"
done
for f in /etc/macchina/github-supervisore /var/lib/agente-claude/token; do
  if come cat "$f" >/dev/null; then no "LEGGE $f"; else ok "non legge $f"; fi
done
if come ls /etc/macchina >/dev/null; then no "elenca /etc/macchina"; else ok "non elenca /etc/macchina"; fi
if come test -w /etc/macchina/macchina.toml; then no "scrive macchina.toml"; fi
if runuser -u supervisore -- cat /etc/macchina/macchina.toml >/dev/null; then ok "il supervisore legge macchina.toml"
else no "il supervisore non legge macchina.toml"; fi
if runuser -u supervisore -- cat /etc/macchina/github-supervisore >/dev/null; then ok "il supervisore legge il suo token"
else no "il supervisore non legge il suo token"; fi

# sudo: exactly `accessi stato`, nothing else.
id osservatore-di-prova >/dev/null 2>&1 || useradd --system -G osservatori osservatore-di-prova
if sudo -l -U osservatore-di-prova /srv/macchina/bin/accessi stato >/dev/null; then ok "sudo accessi stato"
else no "sudo accessi stato non permesso"; fi
for cmd in "/srv/macchina/bin/accessi codex" "/srv/macchina/bin/accessi github-agenti" \
           "/srv/macchina/bin/avvia-agente codex --stato" "/srv/macchina/bin/supervisore salute"; do
  # shellcheck disable=SC2086
  if sudo -l -U osservatore-di-prova $cmd >/dev/null 2>&1; then no "sudo permette $cmd"; fi
done
userdel osservatore-di-prova
exit "$fail"
