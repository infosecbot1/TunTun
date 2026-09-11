from __future__ import annotations

import hashlib
import json
import os
import stat
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from deploy.reachy.recovery_bootstrap import (
    APP_ID,
    DEFAULT_BASE,
    InstallInterrupted,
    InstallStateMachine,
    RecoveryBlocked,
    RecoveryInterrupted,
    SubprocessTargetAdapter,
    UninstallInterrupted,
)
from deploy.reachy.recovery_bootstrap import (
    main as recovery_main,
)

ARTIFACT = "a" * 64
VERSION = "0.1.0-beta.1"
INSTALL_STATES = (
    "preparing",
    "payload_moved",
    "venv_created",
    "wheels_installed",
    "firewall_installed",
    "link_switched",
    "registered",
    "started",
    "healthy",
)
RECOVERY_INVERSES = (
    "stop_candidate",
    "restore_current",
    "restore_firewall",
    "restore_registration",
    "restore_recovery_hook",
    "delete_candidate",
)
UNINSTALL_BOUNDARIES = (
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
)


@dataclass
class FakeTargetAdapter:
    managed_entrypoint: str | None = None
    managed_process_running: bool = False
    recovery_hook_digest: str | None = None
    firewall_generation: str | None = None
    units_enabled: tuple[str, ...] = ()
    unrelated_apps: set[str] = field(default_factory=lambda: {"org.example.other"})
    events: list[str] = field(default_factory=list)
    lock_sensitive_events: list[str] = field(default_factory=list)
    fail_at: str | None = None
    fail_with_recovery_blocked_at: str | None = None
    daemon_failure: str | None = None
    package_download_dns_or_connect_count: int = 0

    def mark(self, event: str) -> None:
        self.events.append(event)
        if self.fail_with_recovery_blocked_at == event:
            raise RecoveryBlocked(event)
        if self.fail_at == event:
            raise RuntimeError(event)

    def register_recovery_hook(self, *, hook_path: Path, hook_sha256: str, lock_held: bool) -> None:
        assert lock_held
        assert hook_path.name == "recovery_bootstrap.py"
        self.mark("recovery_hook_register")
        self.recovery_hook_digest = hook_sha256

    def verify_recovery_hook(self, *, hook_sha256: str, lock_held: bool) -> None:
        assert lock_held
        self.mark("recovery_hook_verify")
        if self.daemon_failure == "verify_recovery_hook":
            raise RuntimeError("hook verify failed")
        if self.recovery_hook_digest != hook_sha256:
            raise RuntimeError("hook digest mismatch")

    def verify_recovery_hook_absent(self, *, lock_held: bool) -> None:
        assert lock_held
        self.mark("recovery_hook_verify_absent")
        if self.recovery_hook_digest is not None:
            raise RuntimeError("hook still present")

    def create_venv(self, release: Path, *, interpreter: str, lock_held: bool) -> None:
        assert lock_held
        assert interpreter == "/venvs/apps_venv/bin/python3"
        self.mark("create_venv")
        bin_dir = release / ".venv" / "bin"
        bin_dir.mkdir(parents=True)
        executable = bin_dir / "tuntun-edge"
        executable.write_text(f"#!{release}/.venv/bin/python\n")
        executable.chmod(0o700)

    def install_wheels_offline(self, release: Path, *, lock_held: bool) -> None:
        assert lock_held
        self.mark("install_wheels_offline")
        assert (release / "wheelhouse" / "tuntun_edge-0.1.0b1-py3-none-any.whl").is_file()
        assert (release / "wheelhouse" / "tuntun_contracts-0.1.0b1-py3-none-any.whl").is_file()
        assert self.package_download_dns_or_connect_count == 0

    def verify_offline_closure(
        self, release: Path, *, artifact_sha256: str, lock_held: bool
    ) -> None:
        assert lock_held
        self.mark("verify_offline_closure")
        assert release.name == f"{VERSION}-{artifact_sha256}"
        assert (release / ".venv" / "bin" / "tuntun-edge").is_file()
        assert self.package_download_dns_or_connect_count == 0

    def install_firewall_generation(self, release: Path, *, lock_held: bool) -> None:
        assert lock_held
        self.mark("install_firewall_generation")
        self.firewall_generation = release.name
        self.units_enabled = (
            "tuntun-reachy-firewall-baseline.service",
            "tuntun-reachy-firewall.service",
        )

    def restore_firewall(
        self,
        *,
        generation: str | None,
        units_enabled: tuple[str, ...],
        lock_held: bool,
    ) -> None:
        assert lock_held
        self.mark("restore_firewall")
        self.firewall_generation = generation
        self.units_enabled = units_enabled

    def remove_firewall(self, *, lock_held: bool) -> None:
        assert lock_held
        self.mark("remove_firewall")
        self.firewall_generation = None
        self.units_enabled = ()

    def stop_managed_app(self, app_id: str, *, if_present: bool, lock_held: bool) -> None:
        assert app_id == APP_ID
        assert if_present
        assert lock_held
        self.mark("stop_managed_app")
        if self.daemon_failure == "stop":
            raise RuntimeError("stop failed")
        self.managed_process_running = False

    def unregister_managed_app(self, app_id: str, *, if_present: bool, lock_held: bool) -> None:
        assert app_id == APP_ID
        assert if_present
        assert lock_held
        self.mark("unregister_managed_app")
        if self.daemon_failure == "unregister":
            raise RuntimeError("unregister failed")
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
        assert app_id == APP_ID
        assert lock_held
        self.lock_sensitive_events.append("register")
        self.events.append("register_managed_app")
        if (
            self.fail_with_recovery_blocked_at == "register_managed_app"
            and entrypoint.parent.name.endswith(ARTIFACT)
        ):
            raise RecoveryBlocked("register_managed_app")
        if self.fail_at == "register_managed_app":
            raise RuntimeError("register_managed_app")
        assert manifest == entrypoint.parent / "app.toml"
        assert entrypoint.parent.name.endswith(artifact_sha256)
        self.managed_entrypoint = str(entrypoint)

    def start_managed_app(self, app_id: str, *, lock_held: bool) -> None:
        assert app_id == APP_ID
        assert lock_held
        self.lock_sensitive_events.append("start")
        self.events.append("start_managed_app")
        if (
            self.fail_with_recovery_blocked_at == "start_managed_app"
            and self.managed_entrypoint is not None
            and ARTIFACT in self.managed_entrypoint
        ):
            raise RecoveryBlocked("start_managed_app")
        if self.fail_at == "start_managed_app":
            raise RuntimeError("start_managed_app")
        self.managed_process_running = True

    def verify_managed_health(self, app_id: str, *, artifact_sha256: str, lock_held: bool) -> None:
        assert app_id == APP_ID
        assert artifact_sha256 == ARTIFACT
        assert lock_held
        self.lock_sensitive_events.append("health")
        self.mark("verify_managed_health")
        if not self.managed_process_running:
            raise RuntimeError("app is not running")

    def unregister_recovery_hook(self, app_id: str, *, if_present: bool, lock_held: bool) -> None:
        assert app_id == APP_ID
        assert if_present
        assert lock_held
        self.mark("recovery_hook_unregister")
        self.recovery_hook_digest = None

    def inventory(self, *, lock_held: bool) -> dict[str, tuple[str, ...]]:
        assert lock_held
        self.mark("inventory")
        managed_ids = (APP_ID,) if self.managed_entrypoint is not None else ()
        hook_ids = (APP_ID,) if self.recovery_hook_digest is not None else ()
        return {"managed_app_ids": managed_ids, "recovery_hook_ids": hook_ids}


def _payload(tmp_path: Path, name: str = "payload") -> Path:
    root = tmp_path / name
    (root / "wheelhouse").mkdir(parents=True)
    (root / "locks").mkdir()
    (root / "app.toml").write_text(
        "\n".join(
            (
                "[app]",
                f'id="{APP_ID}"',
                f'version="{VERSION}"',
                'entrypoint="entrypoint.sh"',
                'managed_by="reachy-mini-app-assistant"',
                "",
            )
        )
    )
    (root / "entrypoint.sh").write_text("#!/bin/sh\nexec ./.venv/bin/tuntun-edge managed\n")
    (root / "recovery_bootstrap.py").write_bytes(
        Path("deploy/reachy/recovery_bootstrap.py").read_bytes()
    )
    (root / "install_recovery_hook.sh").write_text("#!/bin/sh\n")
    (root / "recover_install.sh").write_text("#!/bin/sh\n")
    (root / "install_payload.sh").write_text("#!/bin/sh\n")
    (root / "compatibility.json").write_text(
        '{"schema_version":"tuntun.reachy-compatibility.v1"}\n'
    )
    (root / "locks" / "uv.lock").write_text("version = 1\n")
    (root / "wheelhouse" / "manifest.json").write_text("{}\n")
    (root / "wheelhouse" / "tuntun_edge-0.1.0b1-py3-none-any.whl").write_bytes(b"edge")
    (root / "wheelhouse" / "tuntun_contracts-0.1.0b1-py3-none-any.whl").write_bytes(b"contracts")
    return root


def _machine(tmp_path: Path, adapter: FakeTargetAdapter) -> InstallStateMachine:
    base = tmp_path / "target" / "apps" / APP_ID
    return InstallStateMachine(base=base, adapter=adapter)


def _seed_prior(machine: InstallStateMachine, adapter: FakeTargetAdapter) -> Path:
    release = machine.base / "releases" / f"{VERSION}-{'b' * 64}"
    release.mkdir(parents=True, mode=0o700)
    machine.base.chmod(0o700)
    (machine.base / "releases").chmod(0o700)
    (release / "app.toml").write_text("[app]\n")
    (release / "entrypoint.sh").write_text("#!/bin/sh\n")
    (machine.base / "current").symlink_to(release)
    adapter.managed_entrypoint = str(release / "entrypoint.sh")
    adapter.managed_process_running = True
    adapter.firewall_generation = "prior-firewall"
    adapter.units_enabled = ("tuntun-reachy-firewall.service",)
    return release


def _seed_prior_hook(machine: InstallStateMachine, adapter: FakeTargetAdapter) -> str:
    recovery = machine.base / "recovery"
    recovery.mkdir(parents=True, mode=0o700)
    machine.base.chmod(0o700)
    recovery.chmod(0o700)
    helper = recovery / "recovery_bootstrap.py"
    helper.write_bytes(Path("deploy/reachy/recovery_bootstrap.py").read_bytes())
    helper.chmod(0o600)
    digest = hashlib.sha256(helper.read_bytes()).hexdigest()
    adapter.recovery_hook_digest = digest
    return digest


def _current_target(machine: InstallStateMachine) -> Path | None:
    current = machine.base / "current"
    if not current.is_symlink():
        return None
    return Path(os.readlink(current))


def _state_file(machine: InstallStateMachine) -> Path:
    return machine.base / "journal" / f"{ARTIFACT}.state"


def _journal(machine: InstallStateMachine) -> dict[str, object]:
    return json.loads(_state_file(machine).read_text())


def test_install_uses_stable_hook_final_path_venv_and_keeps_lock_through_health(
    tmp_path: Path,
) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    payload = _payload(tmp_path)

    outcome = machine.install_from_payload(payload, ARTIFACT)

    final_release = machine.base / "releases" / f"{VERSION}-{ARTIFACT}"
    assert outcome.final_release == final_release
    assert not payload.exists()
    assert _current_target(machine) == final_release
    assert (final_release / ".venv" / "bin" / "tuntun-edge").read_text() == (
        f"#!{final_release}/.venv/bin/python\n"
    )
    stable_hook = machine.base / "recovery" / "recovery_bootstrap.py"
    assert stable_hook.is_file()
    assert stat.S_IMODE(stable_hook.stat(follow_symlinks=False).st_mode) == 0o600
    assert adapter.recovery_hook_digest == hashlib.sha256(stable_hook.read_bytes()).hexdigest()
    assert adapter.lock_sensitive_events == ["register", "start", "health"]
    assert adapter.events.index("recovery_hook_verify") < adapter.events.index("journal:preparing")
    assert adapter.events.index("journal:preparing") < adapter.events.index("payload_renamed")
    assert _journal(machine)["state"] == "complete"


@pytest.mark.parametrize("prior_target", (True, False))
@pytest.mark.parametrize("journal_state", INSTALL_STATES)
@pytest.mark.parametrize("loss_mode", ("sigkill", "power_loss"))
def test_hard_loss_at_every_fsynced_install_state_recovers_idempotently(
    tmp_path: Path,
    prior_target: bool,
    journal_state: str,
    loss_mode: str,
) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    prior_release = _seed_prior(machine, adapter) if prior_target else None
    payload = _payload(tmp_path)

    with pytest.raises(InstallInterrupted):
        machine.install_from_payload(
            payload,
            ARTIFACT,
            interrupt_after_persisted_state=journal_state,
            loss_mode=loss_mode,
        )

    assert _journal(machine)["state"] == journal_state
    first = machine.recover_installation()
    second = machine.recover_installation()

    assert first.terminal_state == "recovered"
    assert second.terminal_state == "recovered"
    assert _journal(machine)["state"] == "recovered"
    assert _current_target(machine) == prior_release
    assert adapter.managed_entrypoint == (
        str(prior_release / "entrypoint.sh") if prior_release is not None else None
    )
    assert adapter.firewall_generation == ("prior-firewall" if prior_target else None)
    assert adapter.units_enabled == (("tuntun-reachy-firewall.service",) if prior_target else ())
    assert machine.incomplete_release_count() == 0


@pytest.mark.parametrize("inverse", RECOVERY_INVERSES)
def test_power_loss_after_each_recovery_inverse_retries_before_terminal_record(
    tmp_path: Path,
    inverse: str,
) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    prior_release = _seed_prior(machine, adapter)
    payload = _payload(tmp_path)
    with pytest.raises(InstallInterrupted):
        machine.install_from_payload(
            payload, ARTIFACT, interrupt_after_persisted_state="registered"
        )

    with pytest.raises(RecoveryInterrupted):
        machine.recover_installation(interrupt_after_inverse=inverse)

    assert _journal(machine)["state"] == "registered"
    recovered = machine.recover_installation()
    assert recovered.terminal_state == "recovered"
    assert _current_target(machine) == prior_release
    assert adapter.managed_entrypoint == str(prior_release / "entrypoint.sh")
    assert machine.incomplete_release_count() == 0


@pytest.mark.parametrize(
    "failed_effect",
    (
        "recovery_hook_verify",
        "create_venv",
        "install_wheels_offline",
        "verify_offline_closure",
        "install_firewall_generation",
        "register_managed_app",
        "start_managed_app",
        "verify_managed_health",
    ),
)
def test_post_mutation_recoveryblocked_rolls_back_under_the_same_lock(
    tmp_path: Path,
    failed_effect: str,
) -> None:
    adapter = FakeTargetAdapter(fail_with_recovery_blocked_at=failed_effect)
    machine = _machine(tmp_path, adapter)
    prior = _seed_prior(machine, adapter)

    with pytest.raises(RecoveryBlocked):
        machine.install_from_payload(_payload(tmp_path), ARTIFACT)

    assert adapter.events.count("lock_acquired") == 1
    assert _current_target(machine) == prior
    assert adapter.managed_entrypoint == str(prior / "entrypoint.sh")
    assert adapter.firewall_generation == "prior-firewall"
    assert machine.incomplete_release_count() == 0


@pytest.mark.parametrize("prior_hook", (True, False))
@pytest.mark.parametrize("journal_state", INSTALL_STATES)
def test_recovery_restores_prior_or_absent_hook_identity_after_every_state(
    tmp_path: Path,
    prior_hook: bool,
    journal_state: str,
) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    if prior_hook:
        _seed_prior(machine, adapter)
        expected_digest = _seed_prior_hook(machine, adapter)
    else:
        expected_digest = None
    payload = _payload(tmp_path)

    with pytest.raises(InstallInterrupted):
        machine.install_from_payload(
            payload, ARTIFACT, interrupt_after_persisted_state=journal_state
        )
    machine.recover_installation()

    stable = machine.base / "recovery" / "recovery_bootstrap.py"
    assert adapter.recovery_hook_digest == expected_digest
    assert stable.exists() is prior_hook
    if expected_digest is not None:
        assert hashlib.sha256(stable.read_bytes()).hexdigest() == expected_digest


def test_lock_symlink_or_wrong_mode_fails_before_shared_state_mutation(tmp_path: Path) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    lock_dir = machine.base / "lock"
    lock_dir.mkdir(parents=True, mode=0o700)
    protected = tmp_path / "protected"
    protected.write_text("unchanged")
    (lock_dir / "install.lock").symlink_to(protected)

    with pytest.raises(RecoveryBlocked):
        machine.install_from_payload(_payload(tmp_path), ARTIFACT)

    assert protected.read_text() == "unchanged"
    assert not (machine.base / "journal").exists()
    assert not (machine.base / "releases").exists()
    assert adapter.events == []


def test_existing_wrong_mode_lock_is_rejected_without_chmod_or_mutation(tmp_path: Path) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    lock_dir = machine.base / "lock"
    lock_dir.mkdir(parents=True, mode=0o700)
    lock_path = lock_dir / "install.lock"
    lock_path.write_text("")
    lock_path.chmod(0o644)

    with pytest.raises(RecoveryBlocked):
        machine.install_from_payload(_payload(tmp_path), ARTIFACT)

    assert stat.S_IMODE(lock_path.stat(follow_symlinks=False).st_mode) == 0o644
    assert not (machine.base / "journal").exists()
    assert adapter.events == []


def test_failure_between_hook_registration_and_first_journal_restores_absent_hook(
    tmp_path: Path,
) -> None:
    adapter = FakeTargetAdapter(fail_at="recovery_hook_verify")
    machine = _machine(tmp_path, adapter)

    with pytest.raises(RecoveryBlocked):
        machine.install_from_payload(_payload(tmp_path), ARTIFACT)

    assert adapter.recovery_hook_digest is None
    assert not (machine.base / "recovery").exists()
    assert not (machine.base / "journal").exists()


@pytest.mark.parametrize(
    "journal_writer",
    (
        lambda path: path.write_text('{"state":"preparing","extra":true}\n'),
        lambda path: path.symlink_to(path.parent / "elsewhere.state"),
    ),
)
def test_untrusted_recovery_journal_cannot_drive_link_delete_or_daemon_operations(
    tmp_path: Path,
    journal_writer: Callable[[Path], None],
) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    (machine.base / "journal").mkdir(parents=True, mode=0o700)
    (machine.base / "releases").mkdir(mode=0o700)
    journal_writer(_state_file(machine))

    with pytest.raises(RecoveryBlocked):
        machine.recover_installation()

    assert adapter.events == []
    assert not (machine.base / "current").exists()


def test_journal_rejects_prior_entrypoint_outside_prior_current_before_recovery(
    tmp_path: Path,
) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    prior = _seed_prior(machine, adapter)
    payload = _payload(tmp_path)
    with pytest.raises(InstallInterrupted):
        machine.install_from_payload(
            payload, ARTIFACT, interrupt_after_persisted_state="registered"
        )
    value = _journal(machine)
    value["previous_registered_entrypoint"] = str(prior.parent / "evil" / "entrypoint.sh")
    _state_file(machine).write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n")

    with pytest.raises(RecoveryBlocked):
        machine.recover_installation()

    assert adapter.managed_entrypoint is not None


def test_journal_rejects_unclosed_firewall_unit_snapshot_before_recovery(tmp_path: Path) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    _seed_prior(machine, adapter)
    payload = _payload(tmp_path)
    with pytest.raises(InstallInterrupted):
        machine.install_from_payload(
            payload, ARTIFACT, interrupt_after_persisted_state="registered"
        )
    value = _journal(machine)
    value["previous_units_enabled"] = ["ssh.service"]
    _state_file(machine).write_text(json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n")

    with pytest.raises(RecoveryBlocked):
        machine.recover_installation()


def test_daemon_failures_during_recovery_persist_needs_owner_recovery(tmp_path: Path) -> None:
    adapter = FakeTargetAdapter(daemon_failure="unregister")
    machine = _machine(tmp_path, adapter)
    payload = _payload(tmp_path)
    with pytest.raises(InstallInterrupted):
        machine.install_from_payload(
            payload, ARTIFACT, interrupt_after_persisted_state="venv_created"
        )

    with pytest.raises(RecoveryBlocked):
        machine.recover_installation()

    assert _journal(machine)["state"] == "needs_owner_recovery"


def test_uninstall_writes_intent_proves_absence_then_removes_only_managed_state(
    tmp_path: Path,
) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    machine.install_from_payload(_payload(tmp_path), ARTIFACT)
    unrelated_before = set(adapter.unrelated_apps)

    outcome = machine.uninstall()

    assert outcome.terminal_state == "uninstalled"
    assert adapter.events.index("uninstall_intent_fsynced") < adapter.events.index(
        "stop_managed_app"
    )
    assert adapter.events.count("inventory") >= 2
    assert adapter.events.index("recovery_hook_unregister") < adapter.events.index(
        "cleanup_helper_removed"
    )
    assert adapter.managed_entrypoint is None
    assert adapter.recovery_hook_digest is None
    assert adapter.firewall_generation is None
    assert adapter.units_enabled == ()
    assert adapter.unrelated_apps == unrelated_before
    assert not (machine.base / "current").exists()
    assert not (machine.base / "releases").exists()
    assert not (machine.base / "journal").exists()
    assert not (machine.base / "recovery").exists()
    assert machine.uninstall().terminal_state == "uninstalled"


@pytest.mark.parametrize("boundary", UNINSTALL_BOUNDARIES)
@pytest.mark.parametrize("loss_mode", ("sigkill", "power_loss"))
def test_uninstall_hard_loss_never_restarts_app_and_resumes_idempotently(
    tmp_path: Path,
    boundary: str,
    loss_mode: str,
) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    machine.install_from_payload(_payload(tmp_path), ARTIFACT)

    with pytest.raises(UninstallInterrupted):
        machine.uninstall(interrupt_after_boundary=boundary, loss_mode=loss_mode)

    assert (
        "start_managed_app"
        not in adapter.events[adapter.events.index("uninstall_intent_fsynced") :]
    )
    resumed = (
        machine.recover_installation()
        if adapter.recovery_hook_digest is not None
        else machine.uninstall()
    )
    assert resumed.terminal_state in {"recovered", "uninstalled"}
    if resumed.terminal_state == "recovered":
        resumed = machine.uninstall()
    assert resumed.terminal_state == "uninstalled"
    assert adapter.managed_entrypoint is None
    assert adapter.recovery_hook_digest is None
    assert machine.incomplete_release_count() == 0


@pytest.mark.parametrize(
    "failed_step", ("stop_managed_app", "inventory", "recovery_hook_unregister")
)
def test_uninstall_preserves_code_until_bounded_absence_proof_succeeds(
    tmp_path: Path,
    failed_step: str,
) -> None:
    adapter = FakeTargetAdapter()
    machine = _machine(tmp_path, adapter)
    machine.install_from_payload(_payload(tmp_path), ARTIFACT)
    before = sorted(path.relative_to(machine.base) for path in machine.base.rglob("*"))
    adapter.fail_at = failed_step

    with pytest.raises(RecoveryBlocked):
        machine.uninstall()

    after = sorted(path.relative_to(machine.base) for path in machine.base.rglob("*"))
    assert after == before or (machine.base / "uninstall.state").exists()
    assert adapter.unrelated_apps == {"org.example.other"}


def test_production_cli_rejects_non_production_base_and_untrusted_payload(tmp_path: Path) -> None:
    assert recovery_main(["recover", "--base", str(tmp_path)]) == 65
    assert (
        recovery_main(
            [
                "install",
                "--base",
                str(DEFAULT_BASE),
                "--payload",
                str(tmp_path / "payload"),
                "--artifact-sha256",
                ARTIFACT,
            ]
        )
        == 65
    )


def test_production_adapter_rejects_duplicate_extra_or_noncanonical_inventory() -> None:
    def runner(
        args: tuple[str, ...],
        *,
        timeout: int,
        env: dict[str, str],
        cwd: Path,
    ) -> bytes:
        del timeout, env, cwd
        assert args[0] == "/usr/bin/reachy-mini-app-assistant"
        if args[1:] == ("inventory", "--json"):
            return b'{"managed_app_ids":[],"managed_app_ids":[],"recovery_hook_ids":[]}\n'
        return b""

    adapter = SubprocessTargetAdapter(command_runner=runner)
    with pytest.raises(RecoveryBlocked):
        adapter.inventory(lock_held=True)


def test_production_adapter_snapshots_absence_from_strict_inventory_not_memory_attrs() -> None:
    calls: list[tuple[str, ...]] = []

    def runner(
        args: tuple[str, ...],
        *,
        timeout: int,
        env: dict[str, str],
        cwd: Path,
    ) -> bytes:
        del timeout, env, cwd
        calls.append(args)
        if args[1:] == ("inventory", "--json"):
            return b'{"managed_app_ids":[],"recovery_hook_ids":[]}\n'
        return b""

    adapter = SubprocessTargetAdapter(command_runner=runner)
    adapter.managed_entrypoint = "/tmp/stale-entrypoint"
    snapshot = adapter.snapshot_runtime(DEFAULT_BASE)

    assert snapshot.registered_entrypoint == ""
    assert calls == [("/usr/bin/reachy-mini-app-assistant", "inventory", "--json")]


def test_production_adapter_fails_closed_for_deferred_firewall_ceremony(tmp_path: Path) -> None:
    adapter = SubprocessTargetAdapter(command_runner=lambda _args, timeout, env, cwd: b"")
    release = tmp_path / f"{VERSION}-{ARTIFACT}"
    release.mkdir()

    with pytest.raises(RecoveryBlocked):
        adapter.install_firewall_generation(release, lock_held=True)


def test_production_wheel_install_rejects_duplicate_or_extra_wheels_before_pip(
    tmp_path: Path,
) -> None:
    commands: list[tuple[str, ...]] = []

    def runner(
        args: tuple[str, ...],
        *,
        timeout: int,
        env: dict[str, str],
        cwd: Path,
    ) -> bytes:
        del timeout, env, cwd
        commands.append(args)
        return b""

    adapter = SubprocessTargetAdapter(command_runner=runner)
    release = tmp_path / f"{VERSION}-{ARTIFACT}"
    wheelhouse = release / "wheelhouse"
    wheelhouse.mkdir(parents=True)
    (release / ".venv" / "bin").mkdir(parents=True)
    (release / ".venv" / "bin" / "python").write_text("")
    (release / "verify_reachy_wheelhouse.py").write_text("")
    for name in (
        "tuntun_edge-0.1.0b1-py3-none-any.whl",
        "tuntun_edge-0.1.0b1-py3-none-any-copy.whl",
        "tuntun_contracts-0.1.0b1-py3-none-any.whl",
    ):
        (wheelhouse / name).write_bytes(b"wheel")

    with pytest.raises(RecoveryBlocked):
        adapter.install_wheels_offline(release, lock_held=True)

    assert commands == []


def test_production_python_runner_receives_closed_env_and_cwd(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    invocations: list[tuple[tuple[str, ...], dict[str, str], Path]] = []

    def runner(
        args: tuple[str, ...],
        *,
        timeout: int,
        env: dict[str, str],
        cwd: Path,
    ) -> bytes:
        del timeout
        invocations.append((args, env, cwd))
        return b""

    monkeypatch.setenv("PYTHONPATH", "/tmp/attacker")
    monkeypatch.setenv("PIP_INDEX_URL", "https://attacker.invalid/simple")
    adapter = SubprocessTargetAdapter(command_runner=runner)
    release = tmp_path / f"{VERSION}-{ARTIFACT}"
    wheelhouse = release / "wheelhouse"
    (release / ".venv" / "bin").mkdir(parents=True)
    (release / ".venv" / "bin" / "python").write_text("")
    (release / ".venv" / "bin" / "tuntun-edge").write_text("")
    (release / "verify_reachy_wheelhouse.py").write_text("")
    wheelhouse.mkdir()
    (wheelhouse / "tuntun_edge-0.1.0b1-py3-none-any.whl").write_bytes(b"edge")
    (wheelhouse / "tuntun_contracts-0.1.0b1-py3-none-any.whl").write_bytes(b"contracts")

    adapter.install_wheels_offline(release, lock_held=True)
    adapter.verify_offline_closure(release, artifact_sha256=ARTIFACT, lock_held=True)

    assert len(invocations) == 3
    expected_env_keys = {
        "LANG",
        "PATH",
        "PIP_DISABLE_PIP_VERSION_CHECK",
        "PIP_NO_INDEX",
        "PYTHONNOUSERSITE",
        "PYTHONSAFEPATH",
        "UV_NO_SYNC",
    }
    for _args, env, cwd in invocations:
        assert set(env) == expected_env_keys
        assert env["PIP_NO_INDEX"] == "1"
        assert env["PYTHONNOUSERSITE"] == "1"
        assert env["PYTHONSAFEPATH"] == "1"
        assert cwd == Path("/")
