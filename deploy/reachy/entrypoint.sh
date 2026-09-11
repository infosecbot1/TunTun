#!/bin/sh
set -eu
base=/var/lib/reachy-mini-app-assistant/apps/com.tuntun.edge
current="$base/current"
boot_gate="$base/firewall/current/boot_gate.py"
release=$(readlink "$current") || exit 70
case "$release" in "$base"/releases/0.1.0-beta.1-*) ;; *) exit 70 ;; esac
[ -d "$release" ] && [ ! -L "$release" ] || exit 70
[ -f "$boot_gate" ] && [ ! -L "$boot_gate" ] || exit 70
/venvs/apps_venv/bin/python3 "$boot_gate" --require-current-boot-receipt
exec "$release/.venv/bin/tuntun-edge" managed
