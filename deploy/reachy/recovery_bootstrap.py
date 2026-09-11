from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast

APP_ID = "com.tuntun.edge"
DEFAULT_BASE = Path("/var/lib/reachy-mini-app-assistant/apps/com.tuntun.edge")
STAGING_BASE = Path("/var/lib/reachy-mini-app-assistant/staging")
ASSISTANT_BINARY = Path("/usr/bin/reachy-mini-app-assistant")
TARGET_PYTHON = "/venvs/apps_venv/bin/python3"
VERSION = "0.1.0-beta.1"
FIREWALL_UNITS = (
    "tuntun-reachy-firewall-baseline.service",
    "tuntun-reachy-firewall.service",
)
FIREWALL_GENERATION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
ARTIFACT_SHA256 = re.compile(r"^[0-9a-f]{64}$")
RELEASE_NAME = re.compile(r"^0[.]1[.]0-beta[.]1-([0-9a-f]{64})$")
INSTALL_STATES = frozenset(
    {
        "preparing",
        "payload_moved",
        "venv_created",
        "wheels_installed",
        "firewall_installed",
        "link_switched",
        "registered",
        "started",
        "healthy",
        "complete",
        "recovered",
        "needs_owner_recovery",
    }
)
JOURNAL_KEYS = frozenset(
    {
        "schema_version",
        "state",
        "artifact_sha256",
        "candidate",
        "previous_current",
        "previous_registered_entrypoint",
        "previous_process_running",
        "previous_recovery_hook_digest",
        "previous_firewall_generation",
        "previous_units_enabled",
    }
)
MAX_JOURNAL_BYTES = 8192


class RecoveryBlocked(RuntimeError):
    """Target state could not be safely recovered without owner intervention."""


class InstallInterrupted(RuntimeError):
    """Synthetic hard-loss injection after an install transition was persisted."""


class RecoveryInterrupted(RuntimeError):
    """Synthetic hard-loss injection after a recovery inverse completed."""


class UninstallInterrupted(RuntimeError):
    """Synthetic hard-loss injection after an uninstall boundary was persisted."""


class TargetAdapter(Protocol):
    def register_recovery_hook(
        self, *, hook_path: Path, hook_sha256: str, lock_held: bool
    ) -> None: ...

    def verify_recovery_hook(self, *, hook_sha256: str, lock_held: bool) -> None: ...

    def verify_recovery_hook_absent(self, *, lock_held: bool) -> None: ...

    def create_venv(self, release: Path, *, interpreter: str, lock_held: bool) -> None: ...

    def install_wheels_offline(self, release: Path, *, lock_held: bool) -> None: ...

    def verify_offline_closure(
        self,
        release: Path,
        *,
        artifact_sha256: str,
        lock_held: bool,
    ) -> None: ...

    def install_firewall_generation(self, release: Path, *, lock_held: bool) -> None: ...

    def restore_firewall(
        self,
        *,
        generation: str | None,
        units_enabled: tuple[str, ...],
        lock_held: bool,
    ) -> None: ...

    def remove_firewall(self, *, lock_held: bool) -> None: ...

    def stop_managed_app(self, app_id: str, *, if_present: bool, lock_held: bool) -> None: ...

    def unregister_managed_app(self, app_id: str, *, if_present: bool, lock_held: bool) -> None: ...

    def register_managed_app(
        self,
        app_id: str,
        *,
        manifest: Path,
        entrypoint: Path,
        artifact_sha256: str,
        lock_held: bool,
    ) -> None: ...

    def start_managed_app(self, app_id: str, *, lock_held: bool) -> None: ...

    def verify_managed_health(
        self,
        app_id: str,
        *,
        artifact_sha256: str,
        lock_held: bool,
    ) -> None: ...

    def unregister_recovery_hook(
        self, app_id: str, *, if_present: bool, lock_held: bool
    ) -> None: ...

    def inventory(self, *, lock_held: bool) -> dict[str, tuple[str, ...]]: ...


class CommandRunner(Protocol):
    def __call__(
        self,
        args: tuple[str, ...],
        *,
        timeout: int,
        env: dict[str, str],
        cwd: Path,
    ) -> bytes: ...


@dataclass(frozen=True, slots=True)
class InstallOutcome:
    terminal_state: str
    final_release: Path | None = None


@dataclass(frozen=True, slots=True)
class RuntimeSnapshot:
    current: str
    registered_entrypoint: str
    process_running: bool
    recovery_hook_digest: str
    firewall_generation: str
    units_enabled: tuple[str, ...]

    @classmethod
    def absent(cls) -> RuntimeSnapshot:
        return cls("", "", False, "", "", ())


class SubprocessTargetAdapter:
    """Production adapter for the Reachy assistant and local target runtime.

    The state machine owns ordering and durability. This adapter only performs
    target actions and fails closed when a capability is unavailable.
    """

    recovery_hook_digest: str | None = None
    managed_entrypoint: str | None = None
    managed_process_running: bool = False
    firewall_generation: str | None = None
    units_enabled: tuple[str, ...] = ()

    def __init__(
        self,
        *,
        command_runner: CommandRunner | None = None,
        assistant_binary: Path = ASSISTANT_BINARY,
    ) -> None:
        if not assistant_binary.is_absolute():
            raise RecoveryBlocked("assistant binary must be absolute")
        self._command_runner = command_runner or _subprocess_runner
        self._assistant_binary = assistant_binary

    def snapshot_runtime(self, base: Path) -> RuntimeSnapshot:
        inventory = self.inventory(lock_held=True)
        managed_present = APP_ID in inventory["managed_app_ids"]
        hook_present = APP_ID in inventory["recovery_hook_ids"]
        current = base / "current"
        recovery = base / "recovery" / "recovery_bootstrap.py"
        firewall_current = base / "firewall" / "current"
        if managed_present:
            if not current.is_symlink():
                raise RecoveryBlocked("cannot snapshot managed app without exact current link")
            current_target = Path(os.readlink(current))
            _require_release_dir(current_target, base)
            # Task-12's currently planned inventory only exposes IDs. Until the
            # qualified assistant exposes exact process/entrypoint state, a
            # production upgrade must fail closed instead of trusting memory.
            raise RecoveryBlocked("production prior managed-app snapshot unavailable")
        if current.exists() or current.is_symlink():
            raise RecoveryBlocked("current link contradicts absent managed inventory")
        hook_digest = ""
        if hook_present:
            hook_digest = hashlib.sha256(
                _read_owned_regular(recovery, max_bytes=2_000_000, mode=0o600)
            ).hexdigest()
        elif recovery.exists() or recovery.is_symlink():
            raise RecoveryBlocked("recovery helper contradicts absent hook inventory")
        if firewall_current.exists() or firewall_current.is_symlink():
            raise RecoveryBlocked("production firewall snapshot unavailable")
        return RuntimeSnapshot(
            current="",
            registered_entrypoint="",
            process_running=False,
            recovery_hook_digest=hook_digest,
            firewall_generation="",
            units_enabled=(),
        )

    def register_recovery_hook(self, *, hook_path: Path, hook_sha256: str, lock_held: bool) -> None:
        _require_true(lock_held, "installer lock is not held")
        self._run(
            "recovery-hook",
            "register",
            "--id",
            APP_ID,
            "--entrypoint",
            f"{TARGET_PYTHON} {hook_path} recover --base {hook_path.parents[1]}",
            "--trigger",
            "boot",
            "--order",
            "before-managed-apps",
            "--atomic",
            "--durable",
        )
        self.recovery_hook_digest = hook_sha256

    def verify_recovery_hook(self, *, hook_sha256: str, lock_held: bool) -> None:
        _require_true(lock_held, "installer lock is not held")
        self._run(
            "recovery-hook",
            "verify",
            "--id",
            APP_ID,
            "--entrypoint-sha256",
            hook_sha256,
            "--trigger",
            "boot",
            "--order",
            "before-managed-apps",
            "--require-durable",
        )

    def verify_recovery_hook_absent(self, *, lock_held: bool) -> None:
        _require_true(lock_held, "installer lock is not held")
        self._run("recovery-hook", "verify-absent", "--id", APP_ID, "--require-durable")

    def create_venv(self, release: Path, *, interpreter: str, lock_held: bool) -> None:
        _require_true(lock_held, "installer lock is not held")
        _require_true(interpreter == TARGET_PYTHON, "unexpected target interpreter")
        self._run_python(
            (interpreter, "-m", "venv", "--system-site-packages", release / ".venv"),
            timeout=120,
        )

    def install_wheels_offline(self, release: Path, *, lock_held: bool) -> None:
        _require_true(lock_held, "installer lock is not held")
        wheelhouse = release / "wheelhouse"
        wheels = sorted(wheelhouse.glob("*.whl"))
        expected = {
            "tuntun_contracts-0.1.0b1-py3-none-any.whl",
            "tuntun_edge-0.1.0b1-py3-none-any.whl",
        }
        if {path.name for path in wheels} != expected:
            raise RecoveryBlocked("closed wheelhouse mismatch")
        verifier = release / "verify_reachy_wheelhouse.py"
        _require_true(
            verifier.is_file() and not verifier.is_symlink(), "wheelhouse verifier missing"
        )
        self._run_python(
            (release / ".venv" / "bin" / "python", verifier, "--verify", release),
            timeout=30,
        )
        self._run_python(
            (
                release / ".venv" / "bin" / "python",
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-deps",
                *wheels,
            ),
            timeout=120,
        )

    def verify_offline_closure(
        self,
        release: Path,
        *,
        artifact_sha256: str,
        lock_held: bool,
    ) -> None:
        _require_true(lock_held, "installer lock is not held")
        self._run_python(
            (
                release / ".venv" / "bin" / "tuntun-edge",
                "verify-install",
                "--app-root",
                release,
                "--compatibility",
                release / "compatibility.json",
                "--artifact-sha256",
                artifact_sha256,
            ),
            timeout=30,
        )

    def install_firewall_generation(self, release: Path, *, lock_held: bool) -> None:
        _require_true(lock_held, "installer lock is not held")
        del release
        # This reviewable tranche proves firewall rollback through the synthetic
        # target adapter. The production unit/table ceremony is deliberately
        # fail-closed until the Task-11 firewall runtime installer is wired.
        raise RecoveryBlocked("production firewall installation is deferred")

    def restore_firewall(
        self,
        *,
        generation: str | None,
        units_enabled: tuple[str, ...],
        lock_held: bool,
    ) -> None:
        _require_true(lock_held, "installer lock is not held")
        if generation is not None or units_enabled:
            raise RecoveryBlocked("production firewall restoration is deferred")
        self.firewall_generation = None
        self.units_enabled = ()

    def remove_firewall(self, *, lock_held: bool) -> None:
        _require_true(lock_held, "installer lock is not held")
        raise RecoveryBlocked("production firewall uninstall is deferred")

    def stop_managed_app(self, app_id: str, *, if_present: bool, lock_held: bool) -> None:
        _require_true(lock_held and if_present and app_id == APP_ID, "invalid stop request")
        self._run("stop", "--id", app_id, "--if-present")
        self.managed_process_running = False

    def unregister_managed_app(self, app_id: str, *, if_present: bool, lock_held: bool) -> None:
        _require_true(lock_held and if_present and app_id == APP_ID, "invalid unregister request")
        self._run("unregister", "--id", app_id, "--if-present")
        self.managed_entrypoint = None

    def register_managed_app(
        self,
        app_id: str,
        *,
        manifest: Path,
        entrypoint: Path,
        artifact_sha256: str,
        lock_held: bool,
    ) -> None:
        _require_true(lock_held and app_id == APP_ID, "invalid register request")
        _require_true(entrypoint.parent.name.endswith(artifact_sha256), "artifact mismatch")
        self._run(
            "register",
            "--id",
            app_id,
            "--manifest",
            str(manifest),
            "--entrypoint",
            str(entrypoint),
            "--atomic",
        )
        self.managed_entrypoint = str(entrypoint)

    def start_managed_app(self, app_id: str, *, lock_held: bool) -> None:
        _require_true(lock_held and app_id == APP_ID, "invalid start request")
        self._run("start", "--id", app_id)
        self.managed_process_running = True

    def verify_managed_health(
        self,
        app_id: str,
        *,
        artifact_sha256: str,
        lock_held: bool,
    ) -> None:
        _require_true(lock_held and app_id == APP_ID, "invalid health request")
        self._run(
            "verify", "--id", app_id, "--artifact-sha256", artifact_sha256, "--health-timeout", "20"
        )

    def unregister_recovery_hook(self, app_id: str, *, if_present: bool, lock_held: bool) -> None:
        _require_true(lock_held and if_present and app_id == APP_ID, "invalid hook unregister")
        self._run("recovery-hook", "unregister", "--id", app_id, "--if-present", "--durable")
        self.recovery_hook_digest = None

    def inventory(self, *, lock_held: bool) -> dict[str, tuple[str, ...]]:
        _require_true(lock_held, "installer lock is not held")
        return _parse_inventory(self._run("inventory", "--json", timeout=10))

    def _run(self, *args: str, timeout: int = 10) -> bytes:
        return self._command_runner(
            (str(self._assistant_binary), *args),
            timeout=timeout,
            env=_closed_assistant_env(),
            cwd=Path("/"),
        )

    def _run_python(
        self,
        args: tuple[Path | str, ...],
        *,
        timeout: int,
        env: dict[str, str] | None = None,
    ) -> None:
        self._command_runner(
            tuple(str(arg) for arg in args),
            timeout=timeout,
            env=_closed_python_env(env),
            cwd=Path("/"),
        )


class InstallStateMachine:
    def __init__(
        self,
        *,
        base: Path = DEFAULT_BASE,
        adapter: TargetAdapter | None = None,
        lock_timeout_seconds: int = 30,
    ) -> None:
        self.base = base
        self.adapter = adapter if adapter is not None else SubprocessTargetAdapter()
        self.lock_timeout_seconds = lock_timeout_seconds
        self._lock_held = False

    def install_from_payload(
        self,
        payload: Path,
        artifact_sha256: str,
        *,
        interrupt_after_persisted_state: str | None = None,
        loss_mode: str = "sigkill",
    ) -> InstallOutcome:
        if ARTIFACT_SHA256.fullmatch(artifact_sha256) is None:
            raise RecoveryBlocked("invalid artifact digest")
        if interrupt_after_persisted_state is not None and (
            interrupt_after_persisted_state not in INSTALL_STATES
            or interrupt_after_persisted_state in {"complete", "recovered", "needs_owner_recovery"}
        ):
            raise ValueError("invalid install interruption state")
        with self._locked(create=True):
            self._recover_incomplete_locked()
            previous = self._snapshot()
            transaction_started = False
            try:
                hook_source = payload / "recovery_bootstrap.py"
                if not hook_source.is_file() or hook_source.is_symlink():
                    raise RecoveryBlocked("candidate recovery bootstrap unavailable")
                transaction_started = True
                self._install_or_verify_stable_hook(hook_source)
                releases = self.base / "releases"
                journal_dir = self.base / "journal"
                _ensure_private_dir(releases)
                _ensure_private_dir(journal_dir)
                self._recover_incomplete_locked()
                destination = releases / f"{VERSION}-{artifact_sha256}"
                if destination.exists() or destination.is_symlink():
                    raise RecoveryBlocked("candidate destination already exists")
                journal = journal_dir / f"{artifact_sha256}.state"
                self._write_journal(
                    journal,
                    "preparing",
                    previous,
                    destination,
                    artifact_sha256,
                    interrupt_after_persisted_state,
                    loss_mode,
                )
                self._rename_payload(payload, destination)
                self._write_journal(
                    journal,
                    "payload_moved",
                    previous,
                    destination,
                    artifact_sha256,
                    interrupt_after_persisted_state,
                    loss_mode,
                )
                self.adapter.create_venv(
                    destination,
                    interpreter=TARGET_PYTHON,
                    lock_held=self._lock_held,
                )
                self._write_journal(
                    journal,
                    "venv_created",
                    previous,
                    destination,
                    artifact_sha256,
                    interrupt_after_persisted_state,
                    loss_mode,
                )
                self.adapter.install_wheels_offline(destination, lock_held=self._lock_held)
                self.adapter.verify_offline_closure(
                    destination,
                    artifact_sha256=artifact_sha256,
                    lock_held=self._lock_held,
                )
                self._write_journal(
                    journal,
                    "wheels_installed",
                    previous,
                    destination,
                    artifact_sha256,
                    interrupt_after_persisted_state,
                    loss_mode,
                )
                self.adapter.install_firewall_generation(destination, lock_held=self._lock_held)
                self._write_journal(
                    journal,
                    "firewall_installed",
                    previous,
                    destination,
                    artifact_sha256,
                    interrupt_after_persisted_state,
                    loss_mode,
                )
                _switch_symlink(self.base / "current", destination)
                self._write_journal(
                    journal,
                    "link_switched",
                    previous,
                    destination,
                    artifact_sha256,
                    interrupt_after_persisted_state,
                    loss_mode,
                )
                self.adapter.register_managed_app(
                    APP_ID,
                    manifest=destination / "app.toml",
                    entrypoint=destination / "entrypoint.sh",
                    artifact_sha256=artifact_sha256,
                    lock_held=self._lock_held,
                )
                self._write_journal(
                    journal,
                    "registered",
                    previous,
                    destination,
                    artifact_sha256,
                    interrupt_after_persisted_state,
                    loss_mode,
                )
                self.adapter.start_managed_app(APP_ID, lock_held=self._lock_held)
                self._write_journal(
                    journal,
                    "started",
                    previous,
                    destination,
                    artifact_sha256,
                    interrupt_after_persisted_state,
                    loss_mode,
                )
                self.adapter.verify_managed_health(
                    APP_ID,
                    artifact_sha256=artifact_sha256,
                    lock_held=self._lock_held,
                )
                self._write_journal(
                    journal,
                    "healthy",
                    previous,
                    destination,
                    artifact_sha256,
                    interrupt_after_persisted_state,
                    loss_mode,
                )
                self._write_journal(journal, "complete", previous, destination, artifact_sha256)
                return InstallOutcome("complete", destination)
            except InstallInterrupted:
                raise
            except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
                if not transaction_started:
                    raise
                try:
                    self._recover_incomplete_locked()
                except Exception as recovery_error:
                    raise RecoveryBlocked("Reachy install recovery failed") from recovery_error
                raise RecoveryBlocked("Reachy install failed and recovery was attempted") from error

    def recover_installation(
        self,
        *,
        interrupt_after_inverse: str | None = None,
    ) -> InstallOutcome:
        with self._locked(create=True):
            if self._uninstall_marker().exists() or self._uninstall_marker().is_symlink():
                self._finish_uninstall_locked()
                return InstallOutcome("uninstalled")
            return self._recover_incomplete_locked(interrupt_after_inverse=interrupt_after_inverse)

    def uninstall(
        self,
        *,
        interrupt_after_boundary: str | None = None,
        loss_mode: str = "sigkill",
    ) -> InstallOutcome:
        with self._locked(create=True):
            return self._uninstall_locked(interrupt_after_boundary, loss_mode)

    def incomplete_release_count(self) -> int:
        releases = self.base / "releases"
        if not releases.is_dir():
            return 0
        return sum(
            1
            for path in releases.iterdir()
            if path.is_dir() and path.name.endswith(f"-{_active_artifact_from_journals(self.base)}")
        )

    def _recover_after_failed_install(self) -> None:
        try:
            with self._locked(create=True):
                self._recover_incomplete_locked()
        except Exception as error:
            raise RecoveryBlocked("Reachy install recovery failed") from error

    def _uninstall_locked(
        self,
        interrupt_after_boundary: str | None,
        loss_mode: str,
    ) -> InstallOutcome:
        if interrupt_after_boundary is not None and interrupt_after_boundary not in {
            "intent_fsynced",
            "stopped",
            "app_unregistered",
            "first_absence_proved",
            "hook_unregistered",
            "final_absence_proved",
            "current_removed",
            "releases_removed",
            "journal_removed",
            "helper_removed",
        }:
            raise ValueError("invalid uninstall boundary")
        if not self._managed_state_present() and not self._uninstall_marker().exists():
            self._attempt_blank_disable()
            return InstallOutcome("uninstalled")
        self._write_uninstall_marker()
        self._maybe_uninstall_interrupt("intent_fsynced", interrupt_after_boundary, loss_mode)
        self._finish_uninstall_locked(interrupt_after_boundary, loss_mode)
        return InstallOutcome("uninstalled")

    def _finish_uninstall_locked(
        self,
        interrupt_after_boundary: str | None = None,
        loss_mode: str = "sigkill",
    ) -> None:
        try:
            _read_uninstall_marker(self._uninstall_marker())
            self.adapter.stop_managed_app(APP_ID, if_present=True, lock_held=self._lock_held)
            self._maybe_uninstall_interrupt("stopped", interrupt_after_boundary, loss_mode)
            self.adapter.unregister_managed_app(APP_ID, if_present=True, lock_held=self._lock_held)
            self._maybe_uninstall_interrupt("app_unregistered", interrupt_after_boundary, loss_mode)
            first = self.adapter.inventory(lock_held=self._lock_held)
            if APP_ID in first["managed_app_ids"]:
                raise RecoveryBlocked("managed app still registered")
            self._maybe_uninstall_interrupt(
                "first_absence_proved", interrupt_after_boundary, loss_mode
            )
            self.adapter.unregister_recovery_hook(
                APP_ID, if_present=True, lock_held=self._lock_held
            )
            self._maybe_uninstall_interrupt(
                "hook_unregistered", interrupt_after_boundary, loss_mode
            )
            final = self.adapter.inventory(lock_held=self._lock_held)
            if APP_ID in final["managed_app_ids"] or APP_ID in final["recovery_hook_ids"]:
                raise RecoveryBlocked("Reachy registrations still present")
            self._maybe_uninstall_interrupt(
                "final_absence_proved", interrupt_after_boundary, loss_mode
            )
            self.adapter.remove_firewall(lock_held=self._lock_held)
            self._cleanup_managed_code(interrupt_after_boundary, loss_mode)
        except UninstallInterrupted:
            raise
        except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as error:
            raise RecoveryBlocked("Reachy uninstall failed") from error

    def _recover_incomplete_locked(
        self,
        *,
        interrupt_after_inverse: str | None = None,
    ) -> InstallOutcome:
        journal_dir = self.base / "journal"
        if not journal_dir.exists() and not journal_dir.is_symlink():
            releases = self.base / "releases"
            if releases.exists() or releases.is_symlink():
                _require_private_dir(releases)
                for release in releases.iterdir():
                    _require_release_dir(release, self.base)
            if (self.base / "current").exists() or (self.base / "current").is_symlink():
                self._snapshot()
            recovery = self.base / "recovery"
            if (
                not (self.base / "current").exists()
                and not (self.base / "current").is_symlink()
                and not releases.exists()
                and not releases.is_symlink()
                and (recovery.exists() or recovery.is_symlink())
            ):
                self.adapter.unregister_recovery_hook(
                    APP_ID, if_present=True, lock_held=self._lock_held
                )
                _require_private_dir(recovery)
                shutil.rmtree(recovery)
                _fsync_dir(self.base)
            return InstallOutcome("recovered")
        _require_private_dir(self.base)
        _require_private_dir(journal_dir)
        releases = self.base / "releases"
        if releases.exists() or releases.is_symlink():
            _require_private_dir(releases)
        terminal = "recovered"
        for path in sorted(journal_dir.iterdir()):
            record = _read_journal(path, self.base)
            state = str(record["state"])
            if state == "needs_owner_recovery":
                raise RecoveryBlocked("journal needs owner recovery")
            if state in {"complete", "recovered"}:
                terminal = state
                continue
            try:
                self._recover_record(record, path, interrupt_after_inverse)
            except RecoveryInterrupted:
                raise
            except Exception as error:
                _write_journal_record(path, {**record, "state": "needs_owner_recovery"}, self.base)
                raise RecoveryBlocked("Reachy recovery failed") from error
            _write_journal_record(path, {**record, "state": "recovered"}, self.base)
            self._emit("journal:recovered")
            terminal = "recovered"
        return InstallOutcome(terminal)

    def _recover_record(
        self,
        record: dict[str, object],
        path: Path,
        interrupt_after_inverse: str | None,
    ) -> None:
        del path
        previous = _snapshot_from_record(record)
        candidate = Path(str(record["candidate"]))
        if candidate.exists() or candidate.is_symlink():
            _require_release_dir(candidate, self.base)
        self.adapter.stop_managed_app(APP_ID, if_present=True, lock_held=self._lock_held)
        self._maybe_recovery_interrupt("stop_candidate", interrupt_after_inverse)
        self._restore_current(previous)
        self._maybe_recovery_interrupt("restore_current", interrupt_after_inverse)
        self.adapter.restore_firewall(
            generation=previous.firewall_generation or None,
            units_enabled=previous.units_enabled,
            lock_held=self._lock_held,
        )
        self._maybe_recovery_interrupt("restore_firewall", interrupt_after_inverse)
        if previous.registered_entrypoint:
            entrypoint = Path(previous.registered_entrypoint)
            self.adapter.register_managed_app(
                APP_ID,
                manifest=entrypoint.parent / "app.toml",
                entrypoint=entrypoint,
                artifact_sha256=entrypoint.parent.name.rsplit("-", 1)[-1],
                lock_held=self._lock_held,
            )
            if previous.process_running:
                self.adapter.start_managed_app(APP_ID, lock_held=self._lock_held)
        else:
            self.adapter.unregister_managed_app(APP_ID, if_present=True, lock_held=self._lock_held)
        self._maybe_recovery_interrupt("restore_registration", interrupt_after_inverse)
        self._restore_recovery_hook(previous)
        self._maybe_recovery_interrupt("restore_recovery_hook", interrupt_after_inverse)
        if (
            candidate != (Path(previous.current) if previous.current else None)
            and candidate.exists()
        ):
            shutil.rmtree(candidate)
            _fsync_dir(self.base / "releases")
        self._maybe_recovery_interrupt("delete_candidate", interrupt_after_inverse)

    def _restore_recovery_hook(self, previous: RuntimeSnapshot) -> None:
        recovery_dir = self.base / "recovery"
        stable = recovery_dir / "recovery_bootstrap.py"
        if previous.recovery_hook_digest:
            raw = _read_owned_regular(stable, max_bytes=2_000_000, mode=0o600)
            digest = hashlib.sha256(raw).hexdigest()
            if digest != previous.recovery_hook_digest:
                raise RecoveryBlocked("prior recovery hook bytes unavailable")
            self.adapter.register_recovery_hook(
                hook_path=stable,
                hook_sha256=digest,
                lock_held=self._lock_held,
            )
            self.adapter.verify_recovery_hook(hook_sha256=digest, lock_held=self._lock_held)
            return
        self.adapter.unregister_recovery_hook(APP_ID, if_present=True, lock_held=self._lock_held)
        if recovery_dir.exists() or recovery_dir.is_symlink():
            _require_private_dir(recovery_dir)
            shutil.rmtree(recovery_dir)
            _fsync_dir(self.base)

    def _restore_current(self, previous: RuntimeSnapshot) -> None:
        current = self.base / "current"
        next_link = self.base / "current.recovery"
        if next_link.exists() or next_link.is_symlink():
            next_link.unlink()
        if not previous.current:
            if current.exists() or current.is_symlink():
                current.unlink()
                _fsync_dir(self.base)
            return
        target = Path(previous.current)
        _require_release_dir(target, self.base)
        next_link.symlink_to(target)
        os.replace(next_link, current)
        _fsync_dir(self.base)

    def _snapshot(self) -> RuntimeSnapshot:
        snapshot_runtime = getattr(self.adapter, "snapshot_runtime", None)
        if callable(snapshot_runtime):
            return cast(Callable[[Path], RuntimeSnapshot], snapshot_runtime)(self.base)
        current = self.base / "current"
        current_target = ""
        if current.exists() or current.is_symlink():
            link_stat = current.lstat()
            if not stat.S_ISLNK(link_stat.st_mode) or link_stat.st_uid != os.geteuid():
                raise RecoveryBlocked("unsafe current link")
            raw_target = os.readlink(current)
            target = Path(raw_target)
            if not target.is_absolute():
                raise RecoveryBlocked("unsafe current link")
            _require_release_dir(target, self.base)
            current_target = str(target)
        return RuntimeSnapshot(
            current=current_target,
            registered_entrypoint=_str_attr(self.adapter, "managed_entrypoint"),
            process_running=bool(getattr(self.adapter, "managed_process_running", False)),
            recovery_hook_digest=_str_attr(self.adapter, "recovery_hook_digest"),
            firewall_generation=_str_attr(self.adapter, "firewall_generation"),
            units_enabled=tuple(getattr(self.adapter, "units_enabled", ())),
        )

    def _install_or_verify_stable_hook(self, source: Path) -> None:
        if not source.is_file() or source.is_symlink():
            raise RecoveryBlocked("candidate recovery bootstrap unavailable")
        hook_dir = self.base / "recovery"
        _ensure_private_dir(hook_dir)
        stable = hook_dir / "recovery_bootstrap.py"
        source_bytes = source.read_bytes()
        source_sha = hashlib.sha256(source_bytes).hexdigest()
        if stable.exists() or stable.is_symlink():
            if stable.is_symlink() or not stable.is_file():
                raise RecoveryBlocked("unsafe stable recovery hook")
            stable_sha = hashlib.sha256(stable.read_bytes()).hexdigest()
            if stable_sha != source_sha:
                raise RecoveryBlocked("mismatched stable recovery hook")
        else:
            _durable_replace_file(stable, source_bytes, mode=0o600)
        stable_sha = hashlib.sha256(stable.read_bytes()).hexdigest()
        self.adapter.register_recovery_hook(
            hook_path=stable,
            hook_sha256=stable_sha,
            lock_held=self._lock_held,
        )
        self.adapter.verify_recovery_hook(hook_sha256=stable_sha, lock_held=self._lock_held)

    def _rename_payload(self, payload: Path, destination: Path) -> None:
        if not payload.is_dir() or payload.is_symlink():
            raise RecoveryBlocked("unsafe payload")
        payload.rename(destination)
        destination.chmod(0o700)
        _fsync_dir(destination.parent)
        self._emit("payload_renamed")

    def _write_journal(
        self,
        journal: Path,
        state: str,
        previous: RuntimeSnapshot,
        candidate: Path,
        artifact_sha256: str,
        interrupt_after: str | None = None,
        loss_mode: str = "sigkill",
    ) -> None:
        record = _record(previous, state, candidate, artifact_sha256)
        _write_journal_record(journal, record, self.base)
        self._emit(f"journal:{state}")
        if interrupt_after == state:
            raise InstallInterrupted(f"{loss_mode} after {state}")

    def _cleanup_managed_code(
        self,
        interrupt_after_boundary: str | None,
        loss_mode: str,
    ) -> None:
        current = self.base / "current"
        if current.exists() or current.is_symlink():
            current.unlink()
            _fsync_dir(self.base)
        self._maybe_uninstall_interrupt("current_removed", interrupt_after_boundary, loss_mode)
        releases = self.base / "releases"
        if releases.exists() or releases.is_symlink():
            _require_private_dir(releases)
            shutil.rmtree(releases)
            _fsync_dir(self.base)
        self._maybe_uninstall_interrupt("releases_removed", interrupt_after_boundary, loss_mode)
        journal = self.base / "journal"
        if journal.exists() or journal.is_symlink():
            _require_private_dir(journal)
            shutil.rmtree(journal)
            _fsync_dir(self.base)
        self._maybe_uninstall_interrupt("journal_removed", interrupt_after_boundary, loss_mode)
        recovery = self.base / "recovery"
        if recovery.exists() or recovery.is_symlink():
            _require_private_dir(recovery)
            helper = recovery / "recovery_bootstrap.py"
            if helper.exists() or helper.is_symlink():
                helper.unlink()
                _fsync_dir(recovery)
            recovery.rmdir()
            _fsync_dir(self.base)
        self._emit("cleanup_helper_removed")
        self._maybe_uninstall_interrupt("helper_removed", interrupt_after_boundary, loss_mode)
        marker = self._uninstall_marker()
        if marker.exists() or marker.is_symlink():
            marker.unlink()
            _fsync_dir(self.base)

    def _managed_state_present(self) -> bool:
        return any(
            (self.base / name).exists() or (self.base / name).is_symlink()
            for name in ("current", "releases", "journal", "recovery", "firewall")
        )

    def _attempt_blank_disable(self) -> None:
        self.adapter.stop_managed_app(APP_ID, if_present=True, lock_held=self._lock_held)
        self.adapter.unregister_managed_app(APP_ID, if_present=True, lock_held=self._lock_held)
        try:
            self.adapter.unregister_recovery_hook(
                APP_ID, if_present=True, lock_held=self._lock_held
            )
        except Exception:
            self.adapter.verify_recovery_hook_absent(lock_held=self._lock_held)
        inventory = self.adapter.inventory(lock_held=self._lock_held)
        if APP_ID in inventory["managed_app_ids"] or APP_ID in inventory["recovery_hook_ids"]:
            raise RecoveryBlocked("blank target disable did not prove absence")

    def _write_uninstall_marker(self) -> None:
        _ensure_private_dir(self.base, parents=True)
        marker = self._uninstall_marker()
        _durable_replace_file(
            marker,
            b'{"schema_version":"tuntun.reachy-uninstall.v1","state":"requested"}\n',
            mode=0o600,
        )
        _read_uninstall_marker(marker)
        self._emit("uninstall_intent_fsynced")

    def _uninstall_marker(self) -> Path:
        return self.base / "uninstall.state"

    def _maybe_recovery_interrupt(self, inverse: str, requested: str | None) -> None:
        if requested == inverse:
            raise RecoveryInterrupted(f"power_loss after {inverse}")

    def _maybe_uninstall_interrupt(
        self,
        boundary: str,
        requested: str | None,
        loss_mode: str,
    ) -> None:
        if requested == boundary:
            raise UninstallInterrupted(f"{loss_mode} after {boundary}")

    @contextmanager
    def _locked(self, *, create: bool) -> Iterator[None]:
        _ensure_private_dir(self.base, parents=True)
        _ensure_private_dir(self.base / "lock")
        lock_path = self.base / "lock" / "install.lock"
        fd = _open_lock(lock_path, create=create)
        try:
            deadline = time.monotonic() + self.lock_timeout_seconds
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError as error:
                    if time.monotonic() >= deadline:
                        raise RecoveryBlocked("installer lock timeout") from error
                    time.sleep(0.05)
            _require_lock_fd(fd, lock_path)
            self._lock_held = True
            self._emit("lock_acquired")
            try:
                yield
            finally:
                self._lock_held = False
        finally:
            os.close(fd)

    def _emit(self, event: str) -> None:
        mark = getattr(self.adapter, "mark", None)
        if callable(mark):
            mark(event)


def _record(
    previous: RuntimeSnapshot,
    state: str,
    candidate: Path,
    artifact_sha256: str,
) -> dict[str, object]:
    return {
        "schema_version": "tuntun.reachy-install-journal.v1",
        "state": state,
        "artifact_sha256": artifact_sha256,
        "candidate": str(candidate),
        "previous_current": previous.current,
        "previous_registered_entrypoint": previous.registered_entrypoint,
        "previous_process_running": previous.process_running,
        "previous_recovery_hook_digest": previous.recovery_hook_digest,
        "previous_firewall_generation": previous.firewall_generation,
        "previous_units_enabled": list(previous.units_enabled),
    }


def _subprocess_runner(
    args: tuple[str, ...],
    *,
    timeout: int,
    env: dict[str, str],
    cwd: Path,
) -> bytes:
    completed = subprocess.run(
        args,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=timeout,
        env=env,
        cwd=cwd,
    )
    return completed.stdout


def _closed_assistant_env() -> dict[str, str]:
    return {"LANG": "C", "PATH": "/usr/bin:/bin"}


def _closed_python_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    value = {
        "LANG": "C",
        "PATH": "/usr/bin:/bin",
        "PIP_NO_INDEX": "1",
        "PIP_DISABLE_PIP_VERSION_CHECK": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTHONSAFEPATH": "1",
        "UV_NO_SYNC": "1",
    }
    for key, item in (extra or {}).items():
        if key in value:
            value[key] = item
    return value


def _parse_inventory(raw: bytes) -> dict[str, tuple[str, ...]]:
    if not 1 <= len(raw) <= 32_768:
        raise RecoveryBlocked("invalid assistant inventory")
    try:
        text = raw.decode("utf-8", errors="strict")
        _require_bounded_inventory_shape(text)
        value = json.loads(
            text,
            object_pairs_hook=_no_duplicate_keys,
            parse_int=lambda _value: (_ for _ in ()).throw(ValueError),
            parse_float=lambda _value: (_ for _ in ()).throw(ValueError),
            parse_constant=lambda _value: (_ for _ in ()).throw(ValueError),
        )
    except (UnicodeError, ValueError, json.JSONDecodeError, RecursionError) as error:
        raise RecoveryBlocked("invalid assistant inventory") from error
    if type(value) is not dict or set(value) != {"managed_app_ids", "recovery_hook_ids"}:
        raise RecoveryBlocked("invalid assistant inventory")
    parsed = {
        "managed_app_ids": _closed_string_tuple(value["managed_app_ids"]),
        "recovery_hook_ids": _closed_string_tuple(value["recovery_hook_ids"]),
    }
    canonical = (
        json.dumps(
            {
                "managed_app_ids": list(parsed["managed_app_ids"]),
                "recovery_hook_ids": list(parsed["recovery_hook_ids"]),
            },
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n"
    ).encode()
    if raw != canonical:
        raise RecoveryBlocked("noncanonical assistant inventory")
    return parsed


def _require_bounded_inventory_shape(text: str) -> None:
    depth = 0
    containers = 0
    tokens = 1
    in_string = False
    escaped = False
    for character in text:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
            continue
        if character == '"':
            in_string = True
        elif character in "[{":
            depth += 1
            containers += 1
            if depth > 2 or containers > 3:
                raise ValueError("inventory shape")
        elif character in "]}":
            depth -= 1
            if depth < 0:
                raise ValueError("inventory shape")
        elif character in ",:":
            tokens += 1
            if tokens > 520:
                raise ValueError("inventory shape")
    if in_string or depth != 0:
        raise ValueError("inventory shape")


def _snapshot_from_record(record: dict[str, object]) -> RuntimeSnapshot:
    units = record["previous_units_enabled"]
    if type(units) is not list or any(type(item) is not str for item in units):
        raise RecoveryBlocked("invalid previous unit snapshot")
    return RuntimeSnapshot(
        current=str(record["previous_current"]),
        registered_entrypoint=str(record["previous_registered_entrypoint"]),
        process_running=bool(record["previous_process_running"]),
        recovery_hook_digest=str(record["previous_recovery_hook_digest"]),
        firewall_generation=str(record["previous_firewall_generation"]),
        units_enabled=tuple(units),
    )


def _write_journal_record(path: Path, record: dict[str, object], base: Path) -> None:
    _validate_record(record, path, base)
    data = (json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n").encode()
    _durable_replace_file(path, data, mode=0o600)


def _read_journal(path: Path, base: Path) -> dict[str, object]:
    if path.is_symlink():
        raise RecoveryBlocked("invalid Reachy recovery journal")
    raw = _read_owned_regular(path, max_bytes=MAX_JOURNAL_BYTES, mode=0o600)
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_no_duplicate_keys,
            parse_float=lambda _value: (_ for _ in ()).throw(ValueError),
            parse_int=int,
        )
    except (UnicodeError, ValueError, json.JSONDecodeError) as error:
        raise RecoveryBlocked("invalid Reachy recovery journal") from error
    if type(value) is not dict:
        raise RecoveryBlocked("invalid Reachy recovery journal")
    _validate_record(value, path, base)
    canonical = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if raw != canonical:
        raise RecoveryBlocked("noncanonical Reachy recovery journal")
    return value


def _validate_record(record: dict[str, object], path: Path, base: Path) -> None:
    if (
        type(record) is not dict
        or set(record) != JOURNAL_KEYS
        or record["schema_version"] != "tuntun.reachy-install-journal.v1"
        or type(record["state"]) is not str
        or record["state"] not in INSTALL_STATES
        or type(record["previous_process_running"]) is not bool
    ):
        raise RecoveryBlocked("invalid Reachy recovery journal")
    for key in (
        "artifact_sha256",
        "candidate",
        "previous_current",
        "previous_registered_entrypoint",
        "previous_recovery_hook_digest",
        "previous_firewall_generation",
    ):
        if type(record[key]) is not str:
            raise RecoveryBlocked("invalid Reachy recovery journal")
    artifact = str(record["artifact_sha256"])
    if ARTIFACT_SHA256.fullmatch(artifact) is None:
        raise RecoveryBlocked("invalid Reachy recovery journal")
    if path.parent != base / "journal" or path.name != f"{artifact}.state":
        raise RecoveryBlocked("invalid Reachy recovery journal path")
    candidate = Path(str(record["candidate"]))
    match = RELEASE_NAME.fullmatch(candidate.name)
    if candidate.parent != base / "releases" or match is None or match.group(1) != artifact:
        raise RecoveryBlocked("invalid Reachy recovery journal")
    previous_current = str(record["previous_current"])
    if previous_current:
        previous = Path(previous_current)
        if previous.parent != base / "releases" or RELEASE_NAME.fullmatch(previous.name) is None:
            raise RecoveryBlocked("invalid Reachy recovery journal")
    previous_entrypoint = str(record["previous_registered_entrypoint"])
    if previous_entrypoint and (
        not previous_current
        or Path(previous_entrypoint) != Path(previous_current) / "entrypoint.sh"
    ):
        raise RecoveryBlocked("invalid Reachy recovery journal")
    previous_hook = str(record["previous_recovery_hook_digest"])
    if previous_hook and ARTIFACT_SHA256.fullmatch(previous_hook) is None:
        raise RecoveryBlocked("invalid Reachy recovery journal")
    firewall_generation = str(record["previous_firewall_generation"])
    if firewall_generation and FIREWALL_GENERATION.fullmatch(firewall_generation) is None:
        raise RecoveryBlocked("invalid Reachy recovery journal")
    units = record["previous_units_enabled"]
    if (
        type(units) is not list
        or any(type(unit) is not str or unit not in FIREWALL_UNITS for unit in units)
        or len(units) != len(set(units))
        or (not firewall_generation and units)
    ):
        raise RecoveryBlocked("invalid Reachy recovery journal")


def _read_uninstall_marker(path: Path) -> None:
    raw = _read_owned_regular(path, max_bytes=256, mode=0o600)
    if raw != b'{"schema_version":"tuntun.reachy-uninstall.v1","state":"requested"}\n':
        raise RecoveryBlocked("invalid Reachy uninstall marker")


def _read_owned_regular(path: Path, *, max_bytes: int, mode: int) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError as error:
        raise RecoveryBlocked("unsafe regular file") from error
    try:
        opened = os.fstat(fd)
        named = path.stat(follow_symlinks=False)
        if (
            not stat.S_ISREG(opened.st_mode)
            or opened.st_uid != os.geteuid()
            or stat.S_IMODE(opened.st_mode) != mode
            or (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino)
            or opened.st_size > max_bytes
        ):
            raise RecoveryBlocked("unsafe regular file")
        chunks: list[bytes] = []
        remaining = opened.st_size
        while remaining > 0:
            chunk = os.read(fd, remaining)
            if not chunk:
                raise RecoveryBlocked("short read")
            chunks.append(chunk)
            remaining -= len(chunk)
        after = os.fstat(fd)
        renamed = path.stat(follow_symlinks=False)
        if (after.st_dev, after.st_ino, after.st_size) != (
            opened.st_dev,
            opened.st_ino,
            opened.st_size,
        ) or (renamed.st_dev, renamed.st_ino) != (opened.st_dev, opened.st_ino):
            raise RecoveryBlocked("regular file changed during read")
        return b"".join(chunks)
    finally:
        os.close(fd)


def _open_lock(path: Path, *, create: bool) -> int:
    if path.is_symlink():
        raise RecoveryBlocked("unsafe installer lock")
    flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    created = False
    try:
        if create:
            try:
                fd = os.open(path, flags | os.O_CREAT | os.O_EXCL, 0o600)
                created = True
            except FileExistsError:
                fd = os.open(path, flags)
        else:
            fd = os.open(path, flags)
    except OSError as error:
        raise RecoveryBlocked("unsafe installer lock") from error
    try:
        if created:
            os.fchmod(fd, 0o600)
        _require_lock_fd(fd, path)
    except Exception:
        os.close(fd)
        raise
    return fd


def _require_lock_fd(fd: int, path: Path) -> None:
    opened = os.fstat(fd)
    named = path.stat(follow_symlinks=False)
    if (
        not stat.S_ISREG(opened.st_mode)
        or opened.st_uid != os.geteuid()
        or stat.S_IMODE(opened.st_mode) != 0o600
        or (opened.st_dev, opened.st_ino) != (named.st_dev, named.st_ino)
    ):
        raise RecoveryBlocked("unsafe installer lock")


def _ensure_private_dir(path: Path, *, parents: bool = False) -> None:
    if path.is_symlink():
        raise RecoveryBlocked("unsafe private directory")
    path.mkdir(mode=0o700, parents=parents, exist_ok=True)
    _require_private_dir(path)


def _require_private_dir(path: Path) -> None:
    metadata = path.stat(follow_symlinks=False)
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or metadata.st_uid != os.geteuid()
        or stat.S_IMODE(metadata.st_mode) != 0o700
    ):
        raise RecoveryBlocked("unsafe private directory")


def _require_release_dir(path: Path, base: Path) -> None:
    if path.parent != base / "releases" or RELEASE_NAME.fullmatch(path.name) is None:
        raise RecoveryBlocked("unsafe Reachy release")
    _require_private_dir(path)


def _durable_replace_file(path: Path, data: bytes, *, mode: int) -> None:
    _ensure_private_dir(path.parent, parents=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    tmp = Path(tmp_name)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
        path.chmod(mode)
        _fsync_dir(path.parent)
    finally:
        if tmp.exists() or tmp.is_symlink():
            tmp.unlink()


def _switch_symlink(link: Path, target: Path) -> None:
    if not target.is_absolute():
        raise RecoveryBlocked("release target must be absolute")
    tmp = link.with_name(f"{link.name}.next")
    if tmp.exists() or tmp.is_symlink():
        tmp.unlink()
    tmp.symlink_to(target)
    os.replace(tmp, link)
    _fsync_dir(link.parent)


def _fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _fsync_tree(root: Path) -> None:
    for path, dirs, files in os.walk(root):
        for name in files:
            with (Path(path) / name).open("rb") as stream:
                os.fsync(stream.fileno())
        for name in dirs:
            _fsync_dir(Path(path) / name)
    _fsync_dir(root)


def _require_true(value: bool, message: str) -> None:
    if not value:
        raise RecoveryBlocked(message)


def _closed_string_tuple(value: object) -> tuple[str, ...]:
    if type(value) is not list or any(type(item) is not str or len(item) > 128 for item in value):
        raise RecoveryBlocked("invalid assistant inventory")
    if len(value) != len(set(value)):
        raise RecoveryBlocked("invalid assistant inventory")
    return tuple(value)


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _str_attr(adapter: TargetAdapter, name: str) -> str:
    value = getattr(adapter, name, None)
    return value if type(value) is str else ""


def _active_artifact_from_journals(base: Path) -> str:
    journal = base / "journal"
    if not journal.is_dir():
        return ""
    for path in sorted(journal.iterdir()):
        if path.name.endswith(".state"):
            return path.name.removesuffix(".state")
    return ""


def _run_cli(args: argparse.Namespace) -> int:
    if args.base != DEFAULT_BASE:
        return 65
    if args.mode in {"install", "install-hook"} and not _safe_staged_payload_path(
        args.payload if args.mode == "install" else args.source
    ):
        return 65
    machine = InstallStateMachine(base=args.base)
    try:
        if args.mode == "install":
            machine.install_from_payload(args.payload, args.artifact_sha256)
        elif args.mode == "install-hook":
            with machine._locked(create=True):  # noqa: SLF001 - target-side shell adapter only.
                machine._install_or_verify_stable_hook(args.source)  # noqa: SLF001
        elif args.mode == "recover":
            machine.recover_installation()
        elif args.mode == "supervise-uninstall":
            _verify_bootstrap_digest(args.bootstrap_sha256)
            machine.uninstall()
        else:
            raise SystemExit(65)
    except (RecoveryBlocked, OSError, RuntimeError, subprocess.SubprocessError):
        return 70
    return 0


def _verify_bootstrap_digest(expected: str) -> None:
    if ARTIFACT_SHA256.fullmatch(expected) is None:
        raise RecoveryBlocked("invalid bootstrap digest")
    actual = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if actual != expected:
        raise RecoveryBlocked("bootstrap digest mismatch")


def _safe_staged_payload_path(path: Path) -> bool:
    if not path.is_absolute():
        return False
    try:
        path.relative_to(STAGING_BASE)
    except ValueError:
        return False
    return not path.is_symlink()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="mode", required=True)
    install = subparsers.add_parser("install")
    install.add_argument("--base", type=Path, required=True)
    install.add_argument("--payload", type=Path, required=True)
    install.add_argument("--artifact-sha256", required=True)
    install_hook = subparsers.add_parser("install-hook")
    install_hook.add_argument("--base", type=Path, required=True)
    install_hook.add_argument("--source", type=Path, required=True)
    recover = subparsers.add_parser("recover")
    recover.add_argument("--base", type=Path, required=True)
    uninstall = subparsers.add_parser("supervise-uninstall")
    uninstall.add_argument("--base", type=Path, required=True)
    uninstall.add_argument("--bootstrap-sha256", required=True)
    args = parser.parse_args(argv)
    return _run_cli(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
