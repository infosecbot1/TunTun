#!/bin/sh
set -eu
base=/var/lib/reachy-mini-app-assistant/apps/com.tuntun.edge
stable="$base/recovery/recovery_bootstrap.py"
[ -f "$stable" ] && [ ! -L "$stable" ] || exit 70
exec /venvs/apps_venv/bin/python3 "$stable" recover --base "$base"
