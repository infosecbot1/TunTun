#!/bin/sh
set -eu

[ "$#" -eq 1 ] || exit 65
archive=$1
case "$archive" in *:*|-*|*'
'*|*" "*) exit 65 ;; esac
manifest="$archive.manifest.json"
checksum="$archive.sha256"
[ -f "$archive" ] && [ ! -L "$archive" ] || exit 65
[ -f "$manifest" ] && [ ! -L "$manifest" ] || exit 65
[ -f "$checksum" ] && [ ! -L "$checksum" ] || exit 65
script_root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
verifier=$script_root/scripts/verify_reachy_archive.py
local_stage=$(umask 077; mktemp -d "${TMPDIR:-/tmp}/tuntun-reachy-install.XXXXXXXX") || exit 70
trap 'rm -rf "$local_stage"' EXIT INT TERM
archive_name=$(basename "$archive")
manifest_name=$(basename "$manifest")
verified_archive=$local_stage/$archive_name
verified_manifest=$local_stage/$manifest_name
expected=$(python3 - "$archive" "$checksum" "$manifest" "$local_stage" <<'PY'
from __future__ import annotations

import hashlib
import os
import pathlib
import re
import stat
import sys

MAX_ARCHIVE_BYTES = 4 * 1024 * 1024 * 1024
STREAM_BYTES = 1024 * 1024

archive = pathlib.Path(sys.argv[1])
checksum = pathlib.Path(sys.argv[2])
manifest = pathlib.Path(sys.argv[3])
staging = pathlib.Path(sys.argv[4])

def safe_name(name: str) -> str:
    if "/" in name or name in {"", ".", ".."}:
        raise SystemExit(65)
    return name

def open_regular(path: pathlib.Path, limit: int | None = None) -> tuple[int, os.stat_result]:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as error:
        raise SystemExit(65) from error
    opened = os.fstat(fd)
    named = os.stat(path, follow_symlinks=False)
    if (
        not stat.S_ISREG(opened.st_mode)
        or (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino)
        or (limit is not None and opened.st_size > limit)
    ):
        os.close(fd)
        raise SystemExit(65)
    return fd, opened

def unchanged(path: pathlib.Path, fd: int, opened: os.stat_result) -> bool:
    after = os.fstat(fd)
    renamed = os.stat(path, follow_symlinks=False)
    return (
        (
            after.st_dev,
            after.st_ino,
            after.st_size,
            after.st_mtime_ns,
            after.st_ctime_ns,
        )
        == (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
            opened.st_mtime_ns,
            opened.st_ctime_ns,
        )
        and (renamed.st_dev, renamed.st_ino) == (opened.st_dev, opened.st_ino)
    )

def write_staged(name: str, data: bytes) -> None:
    safe_name(name)
    dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    directory = os.open(staging, dir_flags)
    try:
        fd = os.open(
            name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=directory,
        )
        try:
            view = memoryview(data)
            while view:
                written = os.write(fd, view)
                view = view[written:]
            os.fchmod(fd, 0o600)
            os.fsync(fd)
        finally:
            os.close(fd)
        os.fsync(directory)
    except OSError as error:
        raise SystemExit(65) from error
    finally:
        os.close(directory)

def read_stable(path: pathlib.Path, limit: int) -> bytes:
    fd, opened = open_regular(path, limit)
    try:
        chunks = []
        remaining = opened.st_size
        while remaining:
            chunk = os.read(fd, min(STREAM_BYTES, remaining))
            if not chunk:
                raise SystemExit(65)
            chunks.append(chunk)
            remaining -= len(chunk)
        if os.read(fd, 1):
            raise SystemExit(65)
        if not unchanged(path, fd, opened):
            raise SystemExit(65)
        return b"".join(chunks)
    finally:
        os.close(fd)

def copy_archive_stable(path: pathlib.Path, name: str) -> str:
    safe_name(name)
    fd, opened = open_regular(path, MAX_ARCHIVE_BYTES)
    dir_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    directory = os.open(staging, dir_flags)
    output_fd = -1
    try:
        output_fd = os.open(
            name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
            dir_fd=directory,
        )
        hasher = hashlib.sha256()
        remaining = opened.st_size
        while remaining:
            chunk = os.read(fd, min(STREAM_BYTES, remaining))
            if not chunk:
                raise SystemExit(65)
            hasher.update(chunk)
            view = memoryview(chunk)
            while view:
                written = os.write(output_fd, view)
                view = view[written:]
            remaining -= len(chunk)
        if os.read(fd, 1):
            raise SystemExit(65)
        if not unchanged(path, fd, opened):
            raise SystemExit(65)
        os.fchmod(output_fd, 0o600)
        os.fsync(output_fd)
        os.fsync(directory)
        return hasher.hexdigest()
    except OSError as error:
        raise SystemExit(65) from error
    finally:
        if output_fd >= 0:
            os.close(output_fd)
        os.close(directory)
        os.close(fd)

try:
    line = read_stable(checksum, 256).decode("utf-8", errors="strict")
except UnicodeError as error:
    raise SystemExit(65) from error
match = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._-]+)\n", line)
if match is None or match.group(2) != archive.name:
    raise SystemExit(65)
expected = match.group(1)
actual = copy_archive_stable(archive, archive.name)
if actual != expected:
    raise SystemExit(65)
manifest_bytes = read_stable(manifest, 8 * 1024 * 1024)
write_staged(manifest.name, manifest_bytes)
write_staged(checksum.name, line.encode("utf-8"))
print(expected)
PY
)
uv run --project "$script_root" --frozen --offline --no-sync python "$verifier" \
  --archive "$verified_archive" --expected-sha256 "$expected" --manifest "$verified_manifest" || exit 65
target=$(uv run --project "$script_root" --frozen --offline --no-sync tuntunctl reachy commissioned-ssh-target --numeric --plain)
known_hosts=/private/var/lib/tuntun/reachy/known_hosts
target_python=$(uv run --project "$script_root" --frozen --offline --no-sync tuntunctl reachy compatibility --field python-executable)
[ "$target_python" = /venvs/apps_venv/bin/python3 ] || exit 70
remote_stage=$(ssh -o BatchMode=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$known_hosts" -o ConnectTimeout=10 -o ConnectionAttempts=1 -- "$target" 'umask 077; mktemp -d /var/lib/reachy-mini-app-assistant/staging/com.tuntun.edge.XXXXXXXX')
python3 - "$remote_stage" <<'PY'
import re
import sys

if (
    re.fullmatch(
        r"/var/lib/reachy-mini-app-assistant/staging/com[.]tuntun[.]edge[.][A-Za-z0-9]{8}",
        sys.argv[1],
    )
    is None
):
    raise SystemExit(70)
PY
scp -q -o BatchMode=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$known_hosts" -o ConnectTimeout=10 -o ConnectionAttempts=1 -- "$verified_archive" "$verified_manifest" "$verifier" "$target:$remote_stage/"
ssh -o BatchMode=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o UserKnownHostsFile="$known_hosts" -o StrictHostKeyChecking=yes -o ConnectTimeout=10 -o ConnectionAttempts=1 -- "$target" "$target_python" "$remote_stage/verify_reachy_archive.py" --archive "$remote_stage/$archive_name" --expected-sha256 "$expected" --manifest "$remote_stage/$manifest_name" --extract "$remote_stage/payload"
ssh -o BatchMode=yes -o PasswordAuthentication=no -o KbdInteractiveAuthentication=no -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$known_hosts" -o ConnectTimeout=10 -o ConnectionAttempts=1 -- "$target" "$remote_stage/payload/install_payload.sh" "$remote_stage/payload" "$expected"
