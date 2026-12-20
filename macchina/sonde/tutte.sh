#!/usr/bin/env bash
# All the F0 probes, in order (tecnigrafo#1174 F0, tecnigrafo#1165 T10).
# Usage: sudo PROXMOX_IP=<ip> ALTRI_IP="<ip> <ip>" CODEX_CLOUD_ENV=<id> /srv/macchina/codice/sonde/tutte.sh
# The agent probes spend a little quota (tiny prompts, about ten sessions).
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "usa: sudo $0" >&2; exit 2; }
exec python3 /srv/macchina/codice/sonde/sonde.py \
  sistema utenti rete accessi \
  modello-codex modello-claude \
  inesistente-codex inesistente-claude \
  ripresa-codex ripresa-claude \
  sandbox-codex sandbox-claude \
  credenziale claude-init preverifica \
  cloud-codex
