from __future__ import annotations

import os
import platform
from pathlib import Path
from types import SimpleNamespace
from typing import Literal

import pytest
from tuntun_contracts.host_approval import (
    DarwinTrustedExecutionClosure,
    DarwinTrustedSystemExecutableDigests,
    LinuxTrustedExecutionClosure,
    LinuxTrustedSystemExecutableDigests,
)
from tuntun_core.deploy import trusted_commands
from tuntun_core.deploy.trusted_commands import (
    CLOSED_COMMAND_ENV,
    PLATFORM_FIXED_EXECUTABLES,
    CommandResult,
    CommandRunner,
    PreparedCommand,
    TrustedCommandRegistry,
)

EXPECTED_PLATFORM_COMMANDS = {
    "linux-x86_64": {
        "uname": "/usr/bin/uname",
        "id": "/usr/bin/id",
        "stat": "/usr/bin/stat",
    },
    "darwin-arm64": {
        "uname": "/usr/bin/uname",
        "id": "/usr/bin/id",
        "fdesetup": "/usr/bin/fdesetup",
        "security": "/usr/bin/security",
        "route": "/sbin/route",
        "ipconfig": "/usr/sbin/ipconfig",
        "stat": "/usr/bin/stat",
        "plutil": "/usr/bin/plutil",
        "lsof": "/usr/sbin/lsof",
    },
    "darwin-x86_64": {
        "uname": "/usr/bin/uname",
        "id": "/usr/bin/id",
        "fdesetup": "/usr/bin/fdesetup",
        "security": "/usr/bin/security",
        "route": "/sbin/route",
        "ipconfig": "/usr/sbin/ipconfig",
        "stat": "/usr/bin/stat",
        "plutil": "/usr/bin/plutil",
        "lsof": "/usr/sbin/lsof",
    },
}


class _PolicyCommands:
    def as_wire_mapping(self) -> dict[str, dict[str, str]]:
        return EXPECTED_PLATFORM_COMMANDS


class Held:
    def __init__(
        self,
        expected: DarwinTrustedExecutionClosure | LinuxTrustedExecutionClosure,
        executable_path: Path,
    ) -> None:
        self.expected = expected.model_dump()
        self.manifest = SimpleNamespace(
            platform_id=expected.platform_id,
            source_policy_sha256="b" * 64,
        )
        self.source_policy = SimpleNamespace(
            platform_fixed_system_executables=_PolicyCommands(),
        )
        self.policy_sha256 = "b" * 64
        self.release_root = object()
        self.manifest_path = object()
        self._executable_path = executable_path
        self.close_calls = 0
        self.revalidations = 0

    def close_all(self) -> None:
        self.close_calls += 1

    def revalidate_every_identity_and_digest(self) -> bool:
        self.revalidations += 1
        return True

    def open_python_handle(self) -> trusted_commands.native_spawn.ExecutableHandle:
        return trusted_commands.native_spawn.open_executable_handle(self._executable_path)

    def open_system_handle(self, name: str) -> trusted_commands.native_spawn.ExecutableHandle:
        if name not in EXPECTED_PLATFORM_COMMANDS[self.manifest.platform_id]:
            raise RuntimeError("trusted executable unavailable")
        return trusted_commands.native_spawn.open_executable_handle(self._executable_path)

    def open_native_spawn_bridge_handle(self) -> trusted_commands.native_spawn.ExecutableHandle:
        return trusted_commands.native_spawn.open_executable_handle(self._executable_path)

    def native_runtime_handle(self) -> object:
        return object()


def _host_platform_id() -> str:
    return trusted_commands.HOST_PLATFORM_IDS[(platform.system(), platform.machine())]


def _closure(
    platform_id: str | None = None,
) -> DarwinTrustedExecutionClosure | LinuxTrustedExecutionClosure:
    selected = platform_id or _host_platform_id()
    if selected == "linux-x86_64":
        return LinuxTrustedExecutionClosure(
            platform_id="linux-x86_64",
            system_executable_sha256=LinuxTrustedSystemExecutableDigests(
                uname="a" * 64,
                id="a" * 64,
                stat="a" * 64,
            ),
            python_sha256="a" * 64,
            runtime_manifest_sha256="a" * 64,
            preflight_runtime_tar_sha256="a" * 64,
            native_spawn_bridge_sha256="a" * 64,
        )
    darwin_platform: Literal["darwin-arm64", "darwin-x86_64"]
    darwin_platform = "darwin-x86_64" if selected == "darwin-x86_64" else "darwin-arm64"
    return DarwinTrustedExecutionClosure(
        platform_id=darwin_platform,
        system_executable_sha256=DarwinTrustedSystemExecutableDigests(
            uname="a" * 64,
            id="a" * 64,
            fdesetup="a" * 64,
            security="a" * 64,
            route="a" * 64,
            ipconfig="a" * 64,
            stat="a" * 64,
            plutil="a" * 64,
            lsof="a" * 64,
        ),
        python_sha256="a" * 64,
        runtime_manifest_sha256="a" * 64,
        preflight_runtime_tar_sha256="a" * 64,
        native_spawn_bridge_sha256="a" * 64,
    )


def _test_executable(tmp_path: Path) -> Path:
    executable = tmp_path / "trusted-command.sh"
    executable.write_text("#!/bin/sh\nprintf ok\\n")
    executable.chmod(0o755)
    return executable


def _prepared_command_test_executable(tmp_path: Path) -> Path:
    if platform.system() == "Darwin":
        return Path("/usr/bin/uname")
    return _test_executable(tmp_path)


def test_platform_command_inventory_is_fixed_and_platform_specific() -> None:
    assert {
        platform_id: {name: str(path) for name, path in commands.items()}
        for platform_id, commands in PLATFORM_FIXED_EXECUTABLES.items()
    } == EXPECTED_PLATFORM_COMMANDS


def test_path_env_pythonpath_and_shims_cannot_redirect_commands(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    expected = _closure()
    held = Held(expected, _prepared_command_test_executable(tmp_path))
    monkeypatch.setattr(trusted_commands, "open_runtime_closure", lambda *args, **kwargs: held)
    registry = TrustedCommandRegistry.open(
        expected,
        object(),
        object(),
        expected_source_policy_sha256="b" * 64,
    )
    observed: dict[str, object] = {}

    def spawn(
        prepared: PreparedCommand,
        *,
        environment: dict[str, str],
        output_limit: int,
        timeout_seconds: int,
    ) -> CommandResult:
        observed.update(
            prepared=prepared,
            environment=environment,
            output_limit=output_limit,
            timeout_seconds=timeout_seconds,
        )
        return CommandResult(0, "ok\n", "")

    monkeypatch.setattr(trusted_commands.native_spawn, "spawn_verified", spawn)
    monkeypatch.setenv("PATH", "/tmp/attacker")
    monkeypatch.setenv("BASH_ENV", "/tmp/attacker")
    monkeypatch.setenv("PYTHONPATH", "/tmp/attacker")

    assert CommandRunner(registry).run(("uname", "-m")).returncode == 0
    assert type(observed["prepared"]) is PreparedCommand
    assert observed["environment"] == CLOSED_COMMAND_ENV
    assert "BASH_ENV" not in observed["environment"]
    assert "PYTHONPATH" not in observed["environment"]


@pytest.mark.parametrize("failure", ("wrong_source_policy", "post_open_swap", "wrong_platform"))
def test_registry_and_runner_fail_closed_before_spawn(
    failure: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    expected = _closure()
    held = Held(expected, _test_executable(tmp_path))
    if failure == "post_open_swap":
        held.revalidate_every_identity_and_digest = lambda: False  # type: ignore[method-assign]
    monkeypatch.setattr(trusted_commands, "open_runtime_closure", lambda *args, **kwargs: held)
    spawned: list[object] = []
    monkeypatch.setattr(
        trusted_commands.native_spawn,
        "spawn_verified",
        lambda *args, **kwargs: spawned.append((args, kwargs)),
    )

    if failure == "wrong_platform":
        expected = _closure(
            "linux-x86_64" if _host_platform_id() != "linux-x86_64" else "darwin-arm64"
        )
    with pytest.raises(RuntimeError, match="trusted executable unavailable"):
        registry = TrustedCommandRegistry.open(
            expected,
            object(),
            object(),
            expected_source_policy_sha256=(
                "0" * 64 if failure == "wrong_source_policy" else "b" * 64
            ),
        )
        CommandRunner(registry).run(("uname", "-m"))
    assert spawned == []
    if failure != "wrong_platform":
        assert held.close_calls == 1


def test_unknown_command_never_reaches_spawn(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    expected = _closure()
    monkeypatch.setattr(
        trusted_commands,
        "open_runtime_closure",
        lambda *args, **kwargs: Held(expected, _test_executable(tmp_path)),
    )
    registry = TrustedCommandRegistry.open(
        expected,
        object(),
        object(),
        expected_source_policy_sha256="b" * 64,
    )
    with pytest.raises(RuntimeError, match="trusted executable unavailable"):
        CommandRunner(registry).run(("curl", "https://example.invalid"))


def test_frozen_runtime_entry_retains_descriptor_after_path_unlink(tmp_path: Path) -> None:
    executable = _test_executable(tmp_path)
    frozen = trusted_commands._FrozenPath.capture(executable)  # noqa: SLF001

    executable.unlink()

    assert frozen.revalidate()
    handle = frozen.open_executable_handle()
    try:
        assert os.fstat(handle._fd).st_nlink == 0  # noqa: SLF001
    finally:
        handle.close()
        frozen.close()
