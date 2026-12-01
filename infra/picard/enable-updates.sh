#!/usr/bin/env bash
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo 'Als root ausführen.' >&2; exit 1; }
base=/opt/docker/enova
for unit in enova-update.service enova-update.timer; do
  if [ -e "/etc/systemd/system/$unit" ] || [ -L "/etc/systemd/system/$unit" ]; then
    echo "$unit existiert bereits; keine Überschreibung." >&2
    exit 1
  fi
done
python3 "$base/control/deploy.py" status
for unit in enova-update.service enova-update.timer; do
  install -m 0644 "$base/control/$unit" "/etc/systemd/system/$unit"
done
systemctl daemon-reload
systemctl enable --now enova-update.timer
