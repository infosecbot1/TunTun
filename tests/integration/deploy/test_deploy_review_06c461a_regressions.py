from __future__ import annotations

import json
import os
import sys
import tomllib
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from tuntun_core.bootstrap import container as container_module
from tuntun_core.cli.commands import doctor as doctor_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy.lifecycle import (
    InstallationError,
    Installer,
    LifecycleJournal,
    ReleaseLayout,
    UpgradeCoordinator,
)
from tuntun_core.deploy.runtime_control import (
    InstalledPhase1Runtime,
    ServiceRuntimeStatus,
)
from typer.testing import CliRunner


class _Ops:
    def __init__(self) -> None:
        self.events: list[str] = []
        self.backup_path: Path | None = None

    def verify_installed_preflight(self, mode: str = "verify-installed") -> None:
        self.events.append(f"preflight:{mode}")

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
        assert backup == self.backup_path

    def verify_candidate_bundle(self, _bundle: Path, version: str, release: Path) -> None:
        self.events.append("bundle:verify")
        release.mkdir(parents=True, mode=0o700)
        (release / "manifest.json").write_text(
            json.dumps({"version": version}) + "\n",
            encoding="utf-8",
        )
        (release / "manifest.json").chmod(0o400)

    def verify_candidate_storage_compatibility(self) -> None:
        self.events.append("candidate:storage:compatibility")

    def verify_candidate_audit_compatibility(self) -> None:
        self.events.append("candidate:audit:compatibility")

    def verify_candidate_model_compatibility(self) -> None:
        self.events.append("candidate:model:compatibility")

    def verify_candidate_migration_graph(self) -> None:
        self.events.append("candidate:migration:graph")

    def verify_candidate_protocol_compatibility(self) -> None:
        self.events.append("candidate:protocol:compatibility")

    def stop_service(self) -> None:
        self.events.append("service:stop")

    def migrate_storage(self) -> None:
        self.events.append("storage:migrate")

    def start_service(self) -> None:
        self.events.append("service:start")

    def run_candidate_probe(self, probe: str) -> None:
        self.events.append(f"candidate:{probe}_probe")

    def check_readiness(self) -> bool:
        self.events.append("readiness:check")
        return False

    def restore_encrypted_backup(self, backup: Path) -> None:
        self.events.append("backup:restore")
        assert backup == self.backup_path

    def verify_protocol(self) -> None:
        self.events.append("protocol:verify")


def _release(layout: ReleaseLayout, version: str) -> Path:
    layout.ensure_owner_only_roots()
    release = layout.releases / version
    release.mkdir(parents=True, mode=0o700)
    manifest = release / "manifest.json"
    manifest.write_text(f'{{"version":"{version}"}}\n', encoding="utf-8")
    manifest.chmod(0o600)
    return release


def _task1_candidate(root: Path) -> tuple[Path, str]:
    candidate = root / "candidate"
    candidate.mkdir(parents=True, mode=0o700)
    manifest = candidate / "release-manifest.json"
    manifest.write_text('{"candidate_version":"0.1.0-beta.1"}\n', encoding="utf-8")
    manifest.chmod(0o400)
    import hashlib

    return candidate, hashlib.sha256(manifest.read_bytes()).hexdigest()


def _issued_task1_preflight(candidate: Path, manifest_sha256: str) -> SimpleNamespace:
    approval = SimpleNamespace(
        target_id="target:approved01",
        source_policy_sha256="8" * 64,
        one_use_nonce="nonce:task1-issued",
        candidate_commit="1" * 40,
        candidate_tree="2" * 40,
        candidate_manifest_sha256=manifest_sha256,
    )
    seal = SimpleNamespace(
        candidate_root=candidate,
        candidate_commit=approval.candidate_commit,
        candidate_tree=approval.candidate_tree,
        candidate_manifest_sha256=manifest_sha256,
        source_policy_sha256=approval.source_policy_sha256,
    )
    return SimpleNamespace(
        authority_kind="one_use_bootstrap",
        report=SimpleNamespace(ok=True, checks=("task1",)),
        approval=approval,
        candidate=SimpleNamespace(
            root=candidate,
            manifest_path=candidate / "release-manifest.json",
            manifest_file_sha256=manifest_sha256,
        ),
        verification_seal=seal,
    )


def test_core_release_identity_surfaces_beta_candidate_version() -> None:
    root = Path(__file__).resolve().parents[3]
    metadata = tomllib.loads((root / "apps/core/pyproject.toml").read_text(encoding="utf-8"))
    runner = CliRunner()

    result = runner.invoke(app, ["version"])

    assert metadata["project"]["version"] == "0.1.0-beta.1"
    assert result.exit_code == 0
    assert result.stdout == "0.1.0-beta.1\n"


def test_uninstall_shell_routes_through_fixed_trusted_command() -> None:
    root = Path(__file__).resolve().parents[3]
    source = (root / "deploy/macos/uninstall.sh").read_text(encoding="utf-8")

    assert "/usr/local/libexec/tuntun/tuntun-trusted-command" in source
    trusted_uninstall = (
        'exec "$TRUSTED_COMMAND" --home "$OWNER_HOME" -- '
        "tuntunctl update uninstall --preserve-state"
    )
    assert trusted_uninstall in source
    assert "runtime/current/bin/tuntunctl" not in source


def test_doctor_preflight_accepts_installed_lifecycle_modes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str]] = []
    registry = SimpleNamespace(close=lambda: calls.append(("registry", "closed")))
    manifest = SimpleNamespace(
        release_root=tmp_path / "release",
        path=tmp_path / "preflight-runtime-manifest.json",
    )
    container = SimpleNamespace(
        installed_release_manifest=SimpleNamespace(
            current_descriptor_verified_path=lambda: manifest,
        )
    )
    approval = SimpleNamespace(
        execution_closure=object(),
        source_policy_sha256="a" * 64,
    )

    monkeypatch.setattr(doctor_commands, "_production_container", lambda _home: container)
    monkeypatch.setattr(
        doctor_commands,
        "production_installed_approval",
        lambda *, mode, home, container: calls.append(("approval", mode)) or approval,
    )
    monkeypatch.setattr(
        doctor_commands.TrustedCommandRegistry,
        "open",
        lambda *_args, **_kwargs: registry,
    )
    monkeypatch.setattr(doctor_commands, "CommandRunner", lambda _registry: object())

    def run_installed_preflight(
        mode: str,
        _home: Path,
        _runner: object,
        _lan_console: bool,
        _approval: object,
    ) -> doctor_commands.PreflightReport:
        calls.append(("preflight", mode))
        return doctor_commands.PreflightReport(
            "tuntun.preflight.v1",
            mode,  # type: ignore[arg-type]
            True,
            (doctor_commands.Check("installed", True, "ok"),),
            authority_kind="installed",
        )

    monkeypatch.setattr(
        doctor_commands,
        "run_installed_preflight",
        run_installed_preflight,
    )
    runner = CliRunner()

    for mode in ("verify-installed", "upgrade", "repair"):
        result = runner.invoke(app, ["doctor", "preflight", "--mode", mode, "--json"])
        assert result.exit_code == 0, result.output
        assert json.loads(result.stdout)["mode"] == mode

    assert calls == [
        ("approval", "verify-installed"),
        ("preflight", "verify-installed"),
        ("registry", "closed"),
        ("approval", "upgrade"),
        ("preflight", "upgrade"),
        ("registry", "closed"),
        ("approval", "repair"),
        ("preflight", "repair"),
        ("registry", "closed"),
    ]


def test_upgrade_uses_lifecycle_mode_for_installed_preflight_and_protocol_before_switch(
    tmp_path: Path,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    ops = _Ops()

    with pytest.raises(InstallationError, match="candidate readiness unavailable"):
        UpgradeCoordinator(layout, ops).apply(tmp_path / "candidate.tar.zst", "0.1.0-beta.1")

    assert "preflight:upgrade" in ops.events
    protocol_index = ops.events.index("candidate:protocol:compatibility")
    stop_index = ops.events.index("service:stop")
    link_index = ops.events.index("link:switch")
    assert protocol_index < stop_index < link_index


def test_lifecycle_started_steps_include_idempotent_inverse_before_mutation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    ops = _Ops()
    observed_started: list[dict[str, object]] = []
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
            observed_started.extend(
                item
                for item in record.steps
                if item["name"] == "link:switch" and item["state"] == "started"
            )
        real_publish(self, target, events, event=event)

    monkeypatch.setattr(ReleaseLayout, "publish_current", observed_publish)

    with pytest.raises(InstallationError, match="candidate readiness unavailable"):
        UpgradeCoordinator(layout, ops).apply(tmp_path / "candidate.tar.zst", "0.1.0-beta.1")

    assert observed_started
    assert observed_started[-1]["inverse"] == "link:restore"
    assert observed_started[-1]["idempotent_inverse"] is True


def test_bootstrap_container_exports_installed_phase1_application_factory() -> None:
    assert callable(getattr(container_module, "production_installed_phase1_application", None))


def test_installed_phase1_runtime_uses_repository_factory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    settings = SimpleNamespace(network=SimpleNamespace(admin_host="127.0.0.1"))
    status = ServiceRuntimeStatus(
        pid=os.getpid(),
        protocol_version="tuntun.core.phase1.service.v1",
        listeners=(
            "Python TCP 127.0.0.1:8787 (LISTEN)",
            "Python TCP 127.0.0.1:7443 (LISTEN)",
        ),
        probes={
            "privacy": True,
            "listener": True,
            "storage": True,
            "network": True,
            "device": True,
        },
        reachy_available=True,
        edge_gateway_host="127.0.0.1",
        require_rfc1918_lan=False,
    )
    calls: dict[str, object] = {}

    def factory(
        actual_layout: ReleaseLayout,
        actual_settings: object,
        actual_status: object,
    ) -> object:
        calls["layout"] = actual_layout
        calls["settings"] = actual_settings
        calls["status"] = actual_status
        return object()

    monkeypatch.setattr(
        container_module,
        "production_installed_phase1_application",
        factory,
        raising=False,
    )

    app = InstalledPhase1Runtime(layout, settings, status).application()  # type: ignore[arg-type]

    assert app is not None
    assert calls == {"layout": layout, "settings": settings, "status": status}


def test_task2_prefers_task1_public_preflight_consumer(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    candidate, manifest_sha256 = _task1_candidate(tmp_path)
    preflight = _issued_task1_preflight(candidate, manifest_sha256)
    calls: list[tuple[str, object]] = []
    module = ModuleType("tuntun_core.deploy.bootstrap_preflight")

    def is_issued(value: object) -> bool:
        return value is preflight

    def consume_preflight(value: object, *, installer_id: str) -> SimpleNamespace:
        calls.append(("preflight", (value, installer_id)))
        return SimpleNamespace(claim_path=tmp_path / "claim.json")

    def consume_seal(_seal: object, *, installer_id: str) -> object:
        raise AssertionError(f"seal consumer should not be preferred for {installer_id}")

    class Ops(_Ops):
        def verify_candidate_bundle(self, bundle: Path, version: str, release: Path) -> None:
            super().verify_candidate_bundle(bundle, version, release)
            staged_manifest = release / "release-manifest.json"
            staged_manifest.write_bytes((bundle / "release-manifest.json").read_bytes())
            staged_manifest.chmod(0o400)

    module.__dict__["_is_issued_bootstrap_preflight"] = is_issued
    module.__dict__["consume_verified_bootstrap_preflight"] = consume_preflight
    module.__dict__["consume_verified_preflight_seal"] = consume_seal
    monkeypatch.setitem(sys.modules, "tuntun_core.deploy.bootstrap_preflight", module)

    with pytest.raises(InstallationError, match="candidate readiness unavailable"):
        Installer(layout, Ops()).install_verified(candidate, "0.1.0-beta.1", preflight)

    assert calls == [("preflight", (preflight, "installer:phase1-task2"))]
