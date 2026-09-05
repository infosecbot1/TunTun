from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import cast

import pytest
from tuntun_core.deploy import native_spawn


def test_resolve_to_exec_replacement_bytes_never_run(tmp_path: Path) -> None:
    original = tmp_path / "original.sh"
    sentinel = tmp_path / "replacement-ran"
    original.write_text("#!/bin/sh\nprintf 'original\\n'\n")
    original.chmod(0o755)
    replacement = tmp_path / "replacement.sh"
    replacement.write_text(f"#!/bin/sh\ntouch {sentinel}\nprintf 'replacement\\n'\n")
    replacement.chmod(0o755)
    handle = native_spawn.open_executable_handle(original)
    prepared = native_spawn.prepare_verified_command(
        executable=handle,
        argv=("original.sh",),
        runtime=None,
        source_policy_sha256="a" * 64,
    )

    os.replace(replacement, original)

    with pytest.raises(RuntimeError, match="^trusted executable unavailable$"):
        native_spawn.spawn_verified(
            prepared,
            environment={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin"},
            output_limit=65_536,
            timeout_seconds=5,
        )
    assert not sentinel.exists()


def test_prepared_command_is_exact_type_and_one_registry_bound(tmp_path: Path) -> None:
    executable = tmp_path / "ok.sh"
    executable.write_text("#!/bin/sh\nprintf ok\n")
    executable.chmod(0o755)
    handle = native_spawn.open_executable_handle(executable)
    prepared = native_spawn.prepare_verified_command(
        executable=handle,
        argv=("ok.sh",),
        runtime=None,
        source_policy_sha256="a" * 64,
    )

    assert type(prepared) is native_spawn.PreparedCommand
    assert not hasattr(prepared, "path")
    assert not hasattr(prepared, "fd")
    assert (
        native_spawn.spawn_verified(
            prepared,
            environment={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin"},
            output_limit=65_536,
            timeout_seconds=5,
        ).stdout
        == "ok"
    )


def test_spawn_uses_descriptor_exec_path_not_original_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    executable = tmp_path / "ok.sh"
    executable.write_text("#!/bin/sh\nprintf ok\n")
    executable.chmod(0o755)
    handle = native_spawn.open_executable_handle(executable)
    prepared = native_spawn.prepare_verified_command(
        executable=handle,
        argv=("ok.sh",),
        runtime=None,
        source_policy_sha256="a" * 64,
    )
    observed: dict[str, object] = {}

    def run(
        argv: list[str],
        *,
        check: bool,
        capture_output: bool,
        env: dict[str, str],
        timeout: int,
        pass_fds: tuple[int, ...],
        close_fds: bool,
    ) -> subprocess.CompletedProcess[bytes]:
        observed.update(
            argv=argv,
            check=check,
            capture_output=capture_output,
            env=env,
            timeout=timeout,
            pass_fds=pass_fds,
            close_fds=close_fds,
        )
        return subprocess.CompletedProcess(argv, 0, b"ok", b"")

    monkeypatch.setattr("tuntun_core.deploy.native_spawn.subprocess.run", run)

    assert (
        native_spawn.spawn_verified(
            prepared,
            environment={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin"},
            output_limit=65_536,
            timeout_seconds=5,
        ).stdout
        == "ok"
    )
    assert observed["argv"] != [str(executable)]
    argv = cast(list[str], observed["argv"])
    if sys.platform.startswith("linux"):
        assert argv[0].startswith("/proc/self/fd/")
        assert observed["pass_fds"] == (handle._fd,)
    else:
        assert argv[0].startswith("/private/tmp/tuntun-preflight-exec-")
        assert observed["pass_fds"] == ()
    assert observed["close_fds"] is True
