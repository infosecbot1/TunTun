#!/bin/sh
set -eu
[ "$#" -eq 1 ] || exit 65
source=$1
base=/var/lib/reachy-mini-app-assistant/apps/com.tuntun.edge
target_python=/venvs/apps_venv/bin/python3
[ -x "$target_python" ] || exit 70
exec "$target_python" "$source" install-hook --base "$base" --source "$source"
