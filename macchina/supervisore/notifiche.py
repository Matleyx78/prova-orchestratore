"""Notifications from the machine: ntfy on the Proxmox host (4.11).

Alarms that must arrive even when the house is off ("macchina ferma") are
written on GitHub by the public sentinel with the job token, not from here.
"""

from __future__ import annotations

import pathlib
import sys
import urllib.request

TOKEN_FILE = pathlib.Path("/etc/macchina/ntfy-token")


def manda(url: str, titolo: str, testo: str, priorita: str = "default",
          token_file: pathlib.Path = TOKEN_FILE) -> bool:
    """Send to ntfy; print instead when no topic is configured. Never raises."""
    print(f"[notifica] {titolo}: {testo}", file=sys.stderr)
    if not url:
        return False
    headers = {"Title": titolo.encode("utf-8").decode("latin-1", "replace"),
               "Priority": priorita, "Tags": "robot"}
    try:
        headers["Authorization"] = f"Bearer {token_file.read_text(encoding='utf-8').strip()}"
    except OSError:
        pass
    req = urllib.request.Request(url, data=testo.encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15):
            return True
    except Exception as exc:  # noqa: BLE001 - a notification must never stop the machine
        print(f"[notifica] non inviata: {exc}", file=sys.stderr)
        return False
