from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any, cast

import pytest
from fastapi import FastAPI
from tuntun_core.cli.commands import authority as authority_commands
from tuntun_core.cli.commands._lifecycle_common import _INSTALLED_AUTHORITY_SERVICE
from tuntun_core.cli.main import app
from tuntun_core.deploy import runtime_control as runtime_control_module
from tuntun_core.deploy.lifecycle import (
    InstallationError,
    Installer,
    LifecycleJournal,
    LifecycleRecord,
    PathSecurityError,
    ProductionLifecycleOps,
    RecoveryCoordinator,
    ReleaseLayout,
    UpgradeCoordinator,
    _current_release_path,
)
from tuntun_core.deploy.runtime_control import ProductionRuntimeControl, ProductionServiceRuntime
from typer.testing import CliRunner

from tests.conftest import create_database, dispose_database


@dataclass(frozen=True, slots=True)
class _Report:
    ok: bool = True
    checks: tuple[str, ...] = ("task1-preflight",)


@dataclass(frozen=True, slots=True)
class _Task1ApprovalShape:
    target_id: str
    approval_commitment_sha256: str
    source_policy_sha256: str
    execution_closure: object
    one_use_nonce: str
    candidate_commit: str
    candidate_tree: str
    candidate_manifest_sha256: str


@dataclass(frozen=True, slots=True)
class _Task1SealShape:
    candidate_root: Path
    candidate_commit: str
    candidate_tree: str
    candidate_manifest_sha256: str
    source_policy_sha256: str


@dataclass(frozen=True, slots=True)
class _Task1PreflightShape:
    report: _Report
    approval: _Task1ApprovalShape
    candidate: object
    verification_seal: _Task1SealShape
    authority_kind: str = "one_use_bootstrap"


class _Ops:
    def __init__(self, *, readiness_ok: bool = True) -> None:
        self.events: list[str] = []
        self.backup_path: Path | None = None
        self.readiness_ok = readiness_ok

    def verify_installed_preflight(self, mode: str = "verify-installed") -> None:
        del mode
        self.events.append("preflight")

    def activate_privacy_shield(self) -> None:
        self.events.append("privacy:activate")

    def disable_new_provider_attempts(self) -> None:
        self.events.append("providers:disable-new")

    def drain_provider_calls(self) -> None:
        self.events.append("providers:drain-zero")

    def create_encrypted_backup(self, destination: Path) -> None:
        self.events.append("backup:create")
        destination.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        destination.write_text("encrypted-backup\n", encoding="utf-8")
        destination.chmod(0o600)
        self.backup_path = destination

    def verify_encrypted_backup(self, backup: Path) -> None:
        self.events.append("backup:verify")
        if backup != self.backup_path:
            raise AssertionError("backup verification used a different backup")

    def verify_candidate_bundle(self, bundle: Path, version: str, release: Path) -> None:
        self.events.append("bundle:verify")
        if bundle.is_dir():
            _copy_candidate(bundle, release)
            return
        release.mkdir(parents=True, mode=0o700)
        manifest = release / "manifest.json"
        manifest.write_text(f'{{"version":"{version}"}}\n', encoding="utf-8")
        manifest.chmod(0o400)

    def verify_candidate_storage_compatibility(self) -> None:
        self.events.append("candidate:storage:compatibility")

    def verify_candidate_audit_compatibility(self) -> None:
        self.events.append("candidate:audit:compatibility")

    def verify_candidate_model_compatibility(self) -> None:
        self.events.append("candidate:model:compatibility")

    def verify_candidate_migration_graph(self) -> None:
        self.events.append("candidate:migration:graph")

    def stop_service(self) -> None:
        self.events.append("service:stop")

    def start_service(self) -> None:
        self.events.append("service:start")

    def migrate_storage(self) -> None:
        self.events.append("storage:migrate")

    def restore_encrypted_backup(self, backup: Path) -> None:
        self.events.append("backup:restore")
        if backup != self.backup_path:
            raise AssertionError("restore used a different backup")

    def run_candidate_probe(self, probe: str) -> None:
        self.events.append(f"candidate:{probe}_probe")

    def check_readiness(self) -> bool:
        self.events.append("readiness:check")
        return self.readiness_ok

    def verify_protocol(self) -> None:
        self.events.append("protocol:verify")


class _MemoryKeychain:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str], bytes] = {}

    def exists(self, service: str, account: str) -> bool:
        return (service, account) in self.values

    def get(self, service: str, account: str) -> bytes:
        try:
            return self.values[(service, account)]
        except KeyError as error:
            raise RuntimeError("missing secret") from error

    def set(self, service: str, account: str, value: bytes) -> None:
        self.values[(service, account)] = value


class _RunnerResult:
    def __init__(self, returncode: int = 0, stdout: str = '{"ok": true}\n') -> None:
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = ""


def _release(layout: ReleaseLayout, version: str) -> Path:
    layout.ensure_owner_only_roots()
    release = layout.releases / version
    release.mkdir(parents=True, mode=0o700)
    release.chmod(0o700)
    bin_dir = release / "bin"
    bin_dir.mkdir(mode=0o700)
    for name in ("tuntunctl", "tuntun-core-service"):
        executable = bin_dir / name
        executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        executable.chmod(0o500)
    manifest = release / "manifest.json"
    manifest.write_text(f'{{"version":"{version}"}}\n', encoding="utf-8")
    manifest.chmod(0o400)
    return release


def _task1_candidate(tmp_path: Path) -> tuple[Path, str]:
    candidate = tmp_path / "candidate-task1"
    bin_dir = candidate / "bin"
    bin_dir.mkdir(parents=True, mode=0o700)
    candidate.chmod(0o700)
    manifest_payload = {
        "schema_version": "tuntun.release-candidate.manifest.v1",
        "candidate_commit": "1" * 40,
        "candidate_tree": "2" * 40,
        "source_policy_sha256": "3" * 64,
        "preflight_runtime_manifest_sha256": "4" * 64,
        "preflight_runtime_tar_sha256": "5" * 64,
    }
    manifest = candidate / "release-manifest.json"
    manifest.write_text(
        json.dumps(manifest_payload, sort_keys=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    manifest.chmod(0o400)
    for name in ("tuntunctl", "tuntun-core-service"):
        executable = bin_dir / name
        executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        executable.chmod(0o500)
    return candidate, hashlib.sha256(manifest.read_bytes()).hexdigest()


def _task1_preflight(candidate: Path, manifest_sha256: str) -> _Task1PreflightShape:
    approval = _Task1ApprovalShape(
        target_id="target:approved01",
        approval_commitment_sha256="6" * 64,
        source_policy_sha256="3" * 64,
        execution_closure={"platform_id": "darwin-arm64"},
        one_use_nonce="nonce:task1",
        candidate_commit="1" * 40,
        candidate_tree="2" * 40,
        candidate_manifest_sha256=manifest_sha256,
    )
    seal = _Task1SealShape(
        candidate_root=candidate,
        candidate_commit=approval.candidate_commit,
        candidate_tree=approval.candidate_tree,
        candidate_manifest_sha256=manifest_sha256,
        source_policy_sha256=approval.source_policy_sha256,
    )
    return _Task1PreflightShape(
        report=_Report(),
        approval=approval,
        candidate=SimpleNamespace(
            root=candidate,
            manifest_path=candidate / "release-manifest.json",
            manifest_file_sha256=manifest_sha256,
        ),
        verification_seal=seal,
    )


def _copy_candidate(source: Path, destination: Path) -> None:
    if destination.exists():
        raise AssertionError("candidate release already exists")
    shutil.copytree(source, destination)
    for path in destination.rglob("*"):
        if path.is_dir():
            path.chmod(0o700)
        elif path.stat().st_mode & 0o111:
            path.chmod(0o500)
        else:
            path.chmod(0o400)


def _planned_recovery_names(record: LifecycleRecord) -> list[str]:
    return [
        str(item["name"])
        for item in record.recovery
        if item.get("state") == "planned" and item.get("idempotent") is True
    ]


def _task1_host_modules(
    monkeypatch: pytest.MonkeyPatch,
    *,
    runner_result: _RunnerResult | None = None,
) -> list[tuple[str, object]]:
    calls: list[tuple[str, object]] = []
    dummy_container = object()
    monkeypatch.setattr(
        authority_commands,
        "_installed_authority_container",
        lambda _layout: dummy_container,
        raising=False,
    )
    monkeypatch.setattr(
        "tuntun_core.deploy.lifecycle._installed_authority_container",
        lambda _layout: dummy_container,
    )

    approval = SimpleNamespace(
        target_id="target:approved01",
        approval_commitment_sha256="7" * 64,
        source_policy_sha256="8" * 64,
        execution_closure={"platform_id": "darwin-arm64", "python_sha256": "9" * 64},
    )

    def production_installed_approval(
        *,
        mode: str,
        home: Path,
        container: object | None = None,
    ) -> object:
        if container is None:
            raise RuntimeError("container required")
        calls.append(("approval", (mode, home, container)))
        return approval

    host_approval = ModuleType("tuntun_core.deploy.host_approval")
    host_approval.__dict__["production_installed_approval"] = production_installed_approval
    monkeypatch.setitem(sys.modules, "tuntun_core.deploy.host_approval", host_approval)

    class Registry:
        @classmethod
        def open(
            cls,
            expected: object,
            release_root: Path,
            manifest_path: Path,
            *,
            expected_source_policy_sha256: str,
        ) -> Registry:
            calls.append(
                (
                    "registry.open",
                    (
                        expected,
                        release_root,
                        manifest_path,
                        expected_source_policy_sha256,
                    ),
                )
            )
            return cls()

    class Runner:
        def __init__(self, registry: Registry) -> None:
            calls.append(("runner.init", registry))

        def run(self, argv: tuple[str, ...]) -> _RunnerResult:
            calls.append(("runner.run", argv))
            return runner_result or _RunnerResult()

    trusted = ModuleType("tuntun_core.deploy.trusted_commands")
    trusted.__dict__["TrustedCommandRegistry"] = Registry
    trusted.__dict__["CommandRunner"] = Runner
    monkeypatch.setitem(sys.modules, "tuntun_core.deploy.trusted_commands", trusted)
    return calls


def test_install_verified_rejects_structural_task1_preflight_without_native_issuance(
    tmp_path: Path,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    candidate, manifest_sha256 = _task1_candidate(tmp_path)
    preflight = _task1_preflight(candidate, manifest_sha256)
    ops = _Ops()

    with pytest.raises(InstallationError, match="trusted bootstrap unavailable"):
        Installer(layout, ops).install_verified(candidate, "0.1.0-beta.1", preflight)

    assert not layout.root.exists()
    assert ops.events == []


def test_upgrade_checks_candidate_compatibility_before_runtime_link_mutation(
    tmp_path: Path,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    ops = _Ops(readiness_ok=False)

    with pytest.raises(InstallationError, match="candidate readiness unavailable"):
        UpgradeCoordinator(layout, ops).apply(tmp_path / "candidate.tar.zst", "0.1.0-beta.1")

    link_index = ops.events.index("link:switch")
    service_stop_index = ops.events.index("service:stop")
    compatibility = [
        "candidate:storage:compatibility",
        "candidate:audit:compatibility",
        "candidate:model:compatibility",
        "candidate:migration:graph",
    ]
    assert [event for event in ops.events if event in compatibility] == compatibility
    assert all(ops.events.index(event) < service_stop_index for event in compatibility)
    assert service_stop_index < link_index


def test_upgrade_publishes_idempotent_recovery_intent_before_runtime_link_mutation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    ops = _Ops(readiness_ok=False)
    planned_at_switch: list[str] = []
    real_publish = ReleaseLayout.publish_current

    def observed_publish(
        self: ReleaseLayout,
        target: Path,
        events: list[str] | None = None,
        *,
        event: str = "link:switch",
    ) -> None:
        if self == layout and event == "link:switch":
            record = LifecycleJournal(layout).latest()
            assert record is not None
            planned_at_switch.extend(_planned_recovery_names(record))
        real_publish(self, target, events, event=event)

    monkeypatch.setattr(ReleaseLayout, "publish_current", observed_publish)

    with pytest.raises(InstallationError, match="candidate readiness unavailable"):
        UpgradeCoordinator(layout, ops).apply(tmp_path / "candidate.tar.zst", "0.1.0-beta.1")

    assert planned_at_switch == [
        "service:stop",
        "link:restore",
        "database:restore",
        "candidate:remove",
        "staging:remove",
        "service:start",
        "protocol:verify",
    ]


def test_recovery_resume_replays_started_upgrade_record_with_planned_inverse_intent(
    tmp_path: Path,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    candidate = _release(layout, "0.1.0-beta.1")
    layout.publish_current(candidate)
    backup = layout.backups / "0.1.0-beta.1.verified.tuntunbak"
    backup.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    backup.write_text("encrypted-backup\n", encoding="utf-8")
    backup.chmod(0o600)
    bundle = tmp_path / "candidate"
    bundle.mkdir()
    journal = LifecycleJournal(layout)
    record = journal.begin(
        mode="upgrade",
        bundle=bundle,
        version="0.1.0-beta.1",
        previous_current=prior,
    )
    record.backup = str(backup)
    record.candidate = str(candidate)
    record.recovery.extend(
        {
            "name": name,
            "state": "planned",
            "ok": None,
            "error": None,
            "inverse_of": inverse_of,
            "idempotent": True,
        }
        for name, inverse_of in (
            ("service:stop", "service:start"),
            ("link:restore", "link:switch"),
            ("database:restore", "storage:migrate"),
            ("candidate:remove", "bundle:verify"),
            ("staging:remove", "bundle:verify"),
            ("service:start", "service:stop"),
            ("protocol:verify", "service:start"),
        )
    )
    journal.mark_step(record, "backup:verify", "completed", None)
    journal.save(record)
    ops = _Ops()
    ops.backup_path = backup

    RecoveryCoordinator(layout, ops).resume(record.record_id)

    recovered = LifecycleJournal(layout).load(record.record_id)
    assert recovered.state == "recovered"
    assert layout.current.resolve(strict=True) == prior
    assert not candidate.exists()
    assert ops.events == [
        "service:stop",
        "link:restore",
        "backup:restore",
        "service:start",
        "protocol:verify",
    ]


def test_provider_disable_new_uses_budget_freeze_without_duplicate_lifecycle_setting(
    tmp_path: Path,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    layout.ensure_owner_only_roots()
    database = create_database(layout.database)
    try:
        control = ProductionRuntimeControl(layout, database_key=database.key)
        payload = control.disable_new_provider_attempts()

        with database.engine.connect() as connection:
            keys = set(
                connection.exec_driver_sql(
                    "SELECT key FROM runtime_settings WHERE key LIKE ? OR key=?",
                    ("budget.cloud_egress_freeze.%", "providers.lifecycle.disable_new"),
                ).scalars()
            )
        assert payload["ok"] is True
        assert "providers.lifecycle.disable_new" not in keys
        assert any(key.startswith("budget.cloud_egress_freeze.") for key in keys)
    finally:
        dispose_database(database)


def test_authority_publish_and_reopen_bind_task1_verified_host_approval(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    release = _release(ReleaseLayout.for_home(tmp_path), "0.1.0-beta.1")
    keychain = _MemoryKeychain()
    owner_pin = (
        b'{"authority_generation":7,"opaque_target_id":"target:approved01",'
        b'"owner_key_id":"owner:authority:v7","owner_public_key_b64":"' + b"A" * 43 + b'="}'
    )
    keychain.set(_INSTALLED_AUTHORITY_SERVICE, "current-v1", owner_pin)
    calls = _task1_host_modules(monkeypatch)
    monkeypatch.setattr(authority_commands, "require_installed_runtime", lambda: release)
    monkeypatch.setattr(authority_commands, "keychain", lambda: keychain)
    runner = CliRunner()

    published = runner.invoke(app, ["authority", "publish-installed", "--json"])
    reopened = runner.invoke(app, ["authority", "reopen-installed", "--json"])

    assert published.exit_code == 0, published.output
    assert reopened.exit_code == 0, reopened.output
    assert keychain.get(_INSTALLED_AUTHORITY_SERVICE, "current-v1") == owner_pin
    payload = json.loads(published.stdout)
    assert "runtime_sha256" not in payload
    assert payload == {
        "ok": True,
        "approval_commitment_sha256": "7" * 64,
        "execution_closure": {"platform_id": "darwin-arm64", "python_sha256": "9" * 64},
        "source_policy_sha256": "8" * 64,
        "target_id": "target:approved01",
    }
    assert len(calls) == 2
    assert calls[0][0] == "approval"
    assert calls[0][1][0:2] == ("verify-installed", tmp_path)
    assert calls[0][1][2] is not None
    assert calls[1][0] == "approval"
    assert calls[1][1][0:2] == ("verify-installed", tmp_path)
    assert calls[1][1][2] is not None


def test_installed_lifecycle_command_uses_task1_trusted_command_registry(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    layout.ensure_owner_only_roots()
    release = layout.releases / "0.1.0-beta.1"
    release.mkdir(parents=True, mode=0o700)
    manifest = release / "release-manifest.json"
    manifest.write_text("{}\n", encoding="utf-8")
    manifest.chmod(0o400)
    layout.publish_current(release)
    calls = _task1_host_modules(monkeypatch, runner_result=_RunnerResult(stdout='{"ok": true}\n'))

    result = ProductionLifecycleOps(layout)._run_tuntunctl_allowing_failure(
        "service", "probe", "privacy", "--json"
    )

    assert result.returncode == 0
    assert ("runner.run", ("tuntunctl", "service", "probe", "privacy", "--json")) in calls
    approval_calls = [call for call in calls if call[0] == "approval"]
    assert len(approval_calls) == 1
    assert approval_calls[0][1][0:2] == ("verify-installed", tmp_path)
    assert approval_calls[0][1][2] is not None
    registry_calls = [call for call in calls if call[0] == "registry.open"]
    assert registry_calls == [
        (
            "registry.open",
            (
                {"platform_id": "darwin-arm64", "python_sha256": "9" * 64},
                release,
                release / "release-manifest.json",
                "8" * 64,
            ),
        )
    ]


@pytest.mark.parametrize(
    "link_target",
    [
        "releases//0.1.0-alpha.1",
        "releases/./0.1.0-alpha.1",
        "releases/0.1.0-alpha.1/../outside",
        "releases/0.1.0-alpha.1/../../outside",
    ],
)
def test_current_release_rejects_empty_dot_and_nested_dotdot_targets(
    tmp_path: Path,
    link_target: str,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    _release(layout, "0.1.0-alpha.1")
    (layout.releases / "outside").mkdir(mode=0o700)
    (layout.runtime / "outside").mkdir(mode=0o700)
    layout.current.symlink_to(link_target)

    with pytest.raises(PathSecurityError, match="managed current link invalid"):
        _current_release_path(layout)


def test_current_release_rejects_absolute_target_outside_releases(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    _release(layout, "0.1.0-alpha.1")
    outside = tmp_path / "outside-release"
    outside.mkdir(mode=0o700)
    layout.current.symlink_to(outside)

    with pytest.raises(PathSecurityError):
        _current_release_path(layout)


def test_current_release_accepts_valid_relative_release_target(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    release = _release(layout, "0.1.0-alpha.1")
    layout.current.symlink_to(Path("releases") / "0.1.0-alpha.1")

    assert _current_release_path(layout) == release.resolve(strict=True)


def test_current_release_rejects_rebinding_during_resolution(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    _release(layout, "0.1.0-alpha.1")
    _release(layout, "0.1.0-beta.1")
    layout.current.symlink_to(Path("releases") / "0.1.0-alpha.1")
    real_readlink = os.readlink
    rebound = False

    def rebind_current(path: str | bytes | os.PathLike[str] | os.PathLike[bytes]) -> str:
        nonlocal rebound
        target = os.fsdecode(real_readlink(path))
        if Path(os.fsdecode(path)) == layout.current and not rebound:
            rebound = True
            layout.current.unlink()
            layout.current.symlink_to(Path("releases") / "0.1.0-beta.1")
        return target

    monkeypatch.setattr(os, "readlink", rebind_current)

    with pytest.raises(PathSecurityError, match="managed current link changed during operation"):
        _current_release_path(layout)


@pytest.mark.parametrize("ancestor_name", ("root", "runtime", "releases"))
def test_current_release_rejects_non_owner_only_managed_ancestry(
    tmp_path: Path,
    ancestor_name: str,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    layout.ensure_owner_only_roots()
    release = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(release)
    getattr(layout, ancestor_name).chmod(0o770)

    with pytest.raises(PathSecurityError, match="managed path is not owner-only"):
        _current_release_path(layout)


def test_current_release_rejects_symlink_current_parent(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    real_runtime = tmp_path / "real-runtime"
    real_release = real_runtime / "releases" / "0.1.0-alpha.1"
    real_release.mkdir(parents=True, mode=0o700)
    real_release.chmod(0o700)
    layout.root.mkdir(parents=True, mode=0o700)
    layout.root.chmod(0o700)
    layout.runtime.symlink_to(real_runtime, target_is_directory=True)
    layout.current.symlink_to(Path("releases") / "0.1.0-alpha.1")

    with pytest.raises(PathSecurityError, match="managed path is a symlink"):
        _current_release_path(layout)


def test_upgrade_rejects_malformed_current_before_installed_preflight(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    _release(layout, "0.1.0-alpha.1")
    (layout.runtime / "outside").mkdir(mode=0o700)
    layout.current.symlink_to("releases/0.1.0-alpha.1/../../outside")
    ops = _Ops()

    with pytest.raises(PathSecurityError, match="managed current link invalid"):
        UpgradeCoordinator(layout, ops).apply(tmp_path / "candidate.tar.zst", "0.1.0-beta.1")

    assert ops.events == []


def test_install_shell_does_not_execute_mutable_candidate_launcher_path(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[3]
    candidate = tmp_path / "candidate"
    bin_dir = candidate / "bin"
    bin_dir.mkdir(parents=True, mode=0o700)
    marker = tmp_path / "mutable-launcher-executed"
    launcher = bin_dir / "tuntun-verified-launcher"
    launcher.write_text(
        f"#!/bin/sh\n/usr/bin/touch {marker}\nexit 42\n",
        encoding="utf-8",
    )
    launcher.chmod(0o500)

    result = subprocess.run(
        [
            str(root / "deploy/macos/install.sh"),
            "--candidate",
            str(candidate),
            "--bootstrap-authorization",
            str(tmp_path / "authorization.json"),
            "--owner-trust",
            str(tmp_path / "owner-trust.json"),
            "--owner-presence-receipt",
            str(tmp_path / "presence.json"),
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == 70
    assert not marker.exists()


def test_service_runtime_mounts_repository_phase1_composition_not_closed_workflow(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    settings = SimpleNamespace(
        network=SimpleNamespace(
            admin_host="127.0.0.1",
            admin_port=18_787,
            edge_gateway_port=17_443,
            admin_lan_port=8443,
        )
    )
    built: dict[str, object] = {}

    class Runtime:
        def __init__(
            self,
            layout: ReleaseLayout,
            settings: object,
            status: object,
        ) -> None:
            built["layout"] = layout
            built["settings"] = settings
            built["status"] = status

        def application(self) -> FastAPI:
            return FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

        def reachy_available(self) -> bool:
            return True

    monkeypatch.setattr(
        runtime_control_module,
        "InstalledPhase1Runtime",
        Runtime,
        raising=False,
    )
    runtime = ProductionServiceRuntime(
        layout,
        settings,  # type: ignore[arg-type]
        lan_address="127.0.0.1",
        require_rfc1918_lan=False,
        socket_factory=cast(Any, lambda *_args: _ClosedSocket()),
    )

    status = runtime.start()
    runtime.stop()

    assert built["layout"] == layout
    assert built["settings"] == settings
    assert built["status"] == status


class _ClosedSocket:
    def setsockopt(self, *_args: object) -> None:
        return None

    def bind(self, _address: tuple[str, int]) -> None:
        return None

    def listen(self, _backlog: int) -> None:
        return None

    def settimeout(self, _timeout: float) -> None:
        return None

    def accept(self) -> tuple[_ClosedSocket, tuple[str, int]]:
        raise OSError("closed")

    def shutdown(self, _how: int) -> None:
        return None

    def close(self) -> None:
        return None
