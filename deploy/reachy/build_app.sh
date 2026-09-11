#!/bin/sh
set -eu

test -n "${SOURCE_DATE_EPOCH:-}"
test -n "${REACHY_SDK_VERSION:-}"
test -n "${REACHY_DAEMON_VERSION:-}"
test "${REACHY_PYTHON_EXECUTABLE:-}" = "/venvs/apps_venv/bin/python3"
case "${REACHY_PYTHON_VERSION:-}:${REACHY_PYTHON_ABI:-}" in
  3.11:cp311|3.12:cp312) ;;
  *) exit 65 ;;
esac
test "${REACHY_SELECTED_WHEEL_TAG:-}" = "py3-none-any"
case "${REACHY_TARGET_TAG_SET_SHA256:-}" in
  [0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]) ;;
  *) exit 65 ;;
esac
case "${REACHY_RUNTIME_INVENTORY_SHA256:-}" in
  [0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]) ;;
  *) exit 65 ;;
esac

stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT INT TERM
mkdir -p "$stage/locks" "$stage/wheelhouse" dist
cp deploy/reachy/app.toml deploy/reachy/entrypoint.sh deploy/reachy/install_payload.sh deploy/reachy/recover_install.sh deploy/reachy/install_recovery_hook.sh deploy/reachy/recovery_bootstrap.py "$stage"/
cp scripts/verify_reachy_wheelhouse.py "$stage"/verify_reachy_wheelhouse.py
cp uv.lock "$stage/locks/uv.lock"
uv build --frozen --package tuntun-contracts --wheel --out-dir "$stage/wheelhouse"
uv build --frozen --package tuntun-edge --wheel --out-dir "$stage/wheelhouse"
uv run python -m scripts.verify_reachy_wheelhouse --write "$stage" --platform reachy-mini --abi "$REACHY_PYTHON_ABI"
uv_lock_sha256=$(shasum -a 256 "$stage/locks/uv.lock" | awk '{print $1}')
wheelhouse_sha256=$(shasum -a 256 "$stage/wheelhouse/manifest.json" | awk '{print $1}')
python - "$stage" "$uv_lock_sha256" "$wheelhouse_sha256" <<'PY'
import json
import os
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
value = {
    "schema_version": "tuntun.reachy-compatibility.v1",
    "sdk": os.environ["REACHY_SDK_VERSION"],
    "daemon": os.environ["REACHY_DAEMON_VERSION"],
    "python_executable": os.environ["REACHY_PYTHON_EXECUTABLE"],
    "python_version": os.environ["REACHY_PYTHON_VERSION"],
    "python_abi": os.environ["REACHY_PYTHON_ABI"],
    "selected_wheel_tag": os.environ["REACHY_SELECTED_WHEEL_TAG"],
    "target_tag_set_sha256": os.environ["REACHY_TARGET_TAG_SET_SHA256"],
    "runtime_inventory_sha256": os.environ["REACHY_RUNTIME_INVENTORY_SHA256"],
    "uv_lock_sha256": sys.argv[2],
    "wheelhouse_manifest_sha256": sys.argv[3],
    "exact_match": True,
}
(root / "compatibility.json").write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n")
PY
archive=dist/tuntun-edge-0.1.0-beta.1.tar.gz
uv run python -m scripts.deterministic_tar --root "$stage" --output "$archive" --mtime "$SOURCE_DATE_EPOCH"
shasum -a 256 "$archive" | awk '{print $1 "  tuntun-edge-0.1.0-beta.1.tar.gz"}' > "$archive.sha256"
expected=$(awk '{print $1}' "$archive.sha256")
uv run python -m scripts.verify_reachy_archive --archive "$archive" --expected-sha256 "$expected"
