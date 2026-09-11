#!/bin/sh
set -eu

[ "$#" -eq 2 ] || exit 65
payload=$1
artifact_sha256=$2
base=/var/lib/reachy-mini-app-assistant/apps/com.tuntun.edge
target_python=/venvs/apps_venv/bin/python3
[ -x "$target_python" ] || exit 70
exec "$target_python" "$payload/recovery_bootstrap.py" install \
  --base "$base" \
  --payload "$payload" \
  --artifact-sha256 "$artifact_sha256"
