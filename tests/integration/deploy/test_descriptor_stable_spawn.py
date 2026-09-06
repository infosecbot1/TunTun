from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from tuntun_core.deploy import native_spawn


def _native_bridge_handle(tmp_path: Path) -> native_spawn.ExecutableHandle | None:
    if not sys.platform.startswith("darwin"):
        return None
    output = tmp_path / "preflight_spawn.so"
    subprocess.run(
        (
            "cc",
            "-DTUNTUN_PREFLIGHT_BRIDGE_LIBRARY=1",
            "-O2",
            "-g0",
            "-fPIC",
            "native/preflight-spawn/preflight_spawn.c",
            "-o",
            str(output),
            "-dynamiclib",
            "-Wl,-install_name,@rpath/preflight_spawn.so",
        ),
        check=True,
        capture_output=True,
    )
    return native_spawn.open_executable_handle(output)


def test_replaced_path_fails_closed_before_user_bytes_run_on_darwin(tmp_path: Path) -> None:
    if sys.platform.startswith("linux"):
        pytest.skip("Linux retains and executes the opened descriptor")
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
        native_spawn_bridge=_native_bridge_handle(tmp_path),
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


def test_linux_retained_descriptor_runs_original_after_path_replacement(tmp_path: Path) -> None:
    if not sys.platform.startswith("linux"):
        pytest.skip("Linux-only execveat descriptor replacement proof")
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
    result = native_spawn.spawn_verified(
        prepared,
        environment={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin"},
        output_limit=65_536,
        timeout_seconds=5,
    )

    assert result.returncode == 0
    assert result.stdout == "original\n"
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
        native_spawn_bridge=_native_bridge_handle(tmp_path),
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


def test_darwin_spawn_fails_closed_without_verified_native_bridge(tmp_path: Path) -> None:
    if not sys.platform.startswith("darwin"):
        pytest.skip("Darwin-only native bridge requirement")
    executable = tmp_path / "ok.sh"
    executable.write_text("#!/bin/sh\nprintf ok\n")
    executable.chmod(0o755)
    prepared = native_spawn.prepare_verified_command(
        executable=native_spawn.open_executable_handle(executable),
        argv=("ok.sh",),
        runtime=None,
        source_policy_sha256="a" * 64,
    )

    with pytest.raises(RuntimeError, match="^trusted executable unavailable$"):
        native_spawn.spawn_verified(
            prepared,
            environment={"LANG": "C", "LC_ALL": "C", "PATH": "/usr/bin:/bin"},
            output_limit=65_536,
            timeout_seconds=5,
        )


def _strip_c_comments(source: str) -> str:
    import re

    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    return re.sub(r"//.*", "", source)


def test_native_spawn_source_contains_real_platform_implementations() -> None:
    source = _strip_c_comments(Path("native/preflight-spawn/preflight_spawn.c").read_text())

    for token in (
        "execveat",
        "AT_EMPTY_PATH",
        "setpgid",
        "POSIX_SPAWN_START_SUSPENDED",
        "posix_spawn",
        "posix_spawn_file_actions_adddup2",
        "tuntun_spawn_suspended_verified_start",
        "csops",
        "proc_pidpath",
        "expected_cdhash",
        "memcmp",
        "SIGCONT",
        "SIGKILL",
        "waitpid",
    ):
        assert token in source


def test_python_spawn_wrapper_has_no_path_or_copy_execution_fallback() -> None:
    source = Path("apps/core/src/tuntun_core/deploy/native_spawn.py").read_text()

    forbidden = (
        "subprocess.run",
        "shutil.copy",
        "copyfile",
        "/proc/self/fd",
        "mkdtemp",
        "_path_exec_child",
        "os.execve",
    )
    assert all(token not in source for token in forbidden)
