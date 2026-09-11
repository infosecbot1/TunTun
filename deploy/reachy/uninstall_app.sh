#!/bin/sh
set -eu
[ "$#" -eq 0 ] || { printf '%s\n' 'usage: uninstall_app.sh' >&2; exit 65; }
script_root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
helper="$script_root/deploy/reachy/recovery_bootstrap.py"
[ -f "$helper" ] && [ ! -L "$helper" ] || exit 70
helper_sha256=$(shasum -a 256 "$helper" | awk '{print $1}')
case "$helper_sha256" in *[!0-9a-f]*|'') exit 70;; esac
[ "${#helper_sha256}" -eq 64 ] || exit 70
target=$(uv run --project "$script_root" --frozen --offline --no-sync tuntunctl reachy commissioned-ssh-target --numeric --plain)
printf '%s\n' "$target" | grep -Eq '^[a-z_][a-z0-9_-]{0,31}@([0-9]{1,3}[.]){3}[0-9]{1,3}$' || exit 65
target_python=$(uv run --project "$script_root" --frozen --offline --no-sync tuntunctl reachy compatibility --field python-executable)
[ "$target_python" = /venvs/apps_venv/bin/python3 ] || exit 70
known_hosts=/private/var/lib/tuntun/reachy/known_hosts
[ -f "$known_hosts" ] && [ ! -L "$known_hosts" ] || exit 70
remote_stage=$(ssh -o BatchMode=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$known_hosts" -o ConnectTimeout=10 -o ConnectionAttempts=1 -- "$target" 'umask 077; mktemp -d /var/lib/reachy-mini-app-assistant/staging/com.tuntun.edge-uninstall.XXXXXXXX')
printf '%s\n' "$remote_stage" | grep -Eq '^/var/lib/reachy-mini-app-assistant/staging/com[.]tuntun[.]edge-uninstall[.][A-Za-z0-9]{8}$' || exit 70
cleanup() {
  ssh -o BatchMode=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$known_hosts" -o ConnectTimeout=10 -o ConnectionAttempts=1 -- "$target" rm -rf -- "$remote_stage" >/dev/null 2>&1 || :
}
trap cleanup EXIT HUP INT TERM
scp -q -o BatchMode=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$known_hosts" -o ConnectTimeout=10 -o ConnectionAttempts=1 -- "$helper" "$target:$remote_stage/recovery_bootstrap.py"
set +e
ssh -o BatchMode=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$known_hosts" -o ConnectTimeout=10 -o ConnectionAttempts=1 -- "$target" "$target_python" "$remote_stage/recovery_bootstrap.py" supervise-uninstall \
  --base /var/lib/reachy-mini-app-assistant/apps/com.tuntun.edge \
  --bootstrap-sha256 "$helper_sha256"
status=$?
set -e
[ "$status" -eq 0 ] || exit 70
trap - EXIT HUP INT TERM
cleanup
