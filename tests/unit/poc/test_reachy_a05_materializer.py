from __future__ import annotations

import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.adapters.reachy.commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05RemoteStateV1,
    ReachyA05StateStatus,
)
from tuntun_core.adapters.reachy.materializer import (
    ReachyA05CommissioningMaterializationError,
    materialize_reachy_a05_commissioning,
)
from tuntun_core.cli.main import app
from typer.testing import CliRunner

from tests.fixtures.reachy_a05_commissioning import (
    IDENTITY_ARTIFACT,
    IDENTITY_PUBLIC_KEY_BLOB,
    KNOWN_HOSTS_ARTIFACT,
    PINNED_HOST_KEY_BLOB,
    openssh_ed25519_identity,
    private_repository,
    publish_initial_state,
)


def test_materializer_publishes_initial_state_without_private_output(tmp_path: Path) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))

    result = materialize_reachy_a05_commissioning(descriptor, repository=repository)

    state = repository.observe_current_bound_state()
    remote_state = ReachyA05RemoteStateV1(
        schema_version="tuntun.reachy-a05-remote-state.v1",
        deployment=state.deployment,
    )
    assert state.deployment.status is ReachyA05StateStatus.COMMISSIONED
    assert state.deployment.state_generation == 1
    assert state.deployment.ptt_input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
    assert state.identity_path == str(repository.root / "identity")
    assert state.known_hosts_path == str(repository.root / "known_hosts")
    assert (repository.root / "identity").read_bytes() == IDENTITY_ARTIFACT
    assert (repository.root / "known_hosts").read_bytes() == KNOWN_HOSTS_ARTIFACT
    assert result.state_sha256 == hashlib.sha256(canonical_bytes(state)).hexdigest()
    assert result.remote_state_sha256 == hashlib.sha256(canonical_bytes(remote_state)).hexdigest()
    assert result.public_lines() == (
        "reachy-a05-commissioning=published",
        "state_generation=1",
        f"state_sha256={result.state_sha256}",
        f"remote_state_sha256={result.remote_state_sha256}",
        "capability_report_sha256=6666666666666666666666666666666666666666666666666666666666666666",
        "runtime_inventory_sha256=4444444444444444444444444444444444444444444444444444444444444444",
        "dispatcher_sha256=7777777777777777777777777777777777777777777777777777777777777777",
        "authorized_key_line_sha256=8888888888888888888888888888888888888888888888888888888888888888",
        "attended_ceremony=required",
        "physical_success=not_claimed",
        (
            "checklist=prove_recovery_before_ssh_hardening,"
            "install_reviewed_dispatcher_without_forced_key,"
            "seed_remote_state_v1_before_forced_key,"
            "append_exact_forced_key_line,"
            "prove_key_only_forced_command_boundary,"
            "record_physical_success_only_after_supervised_tests"
        ),
    )
    public_text = "\n".join(result.public_lines())
    for forbidden in (
        "192.168.50.22",
        "owner",
        str(repository.root),
        "identity",
        "known_hosts",
        "ssh-ed25519",
        "PRIVATE",
    ):
        assert forbidden not in public_text


def test_materializer_rejects_stale_initial_cas_without_replacing_artifacts(
    tmp_path: Path,
) -> None:
    repository = private_repository(tmp_path)
    publish_initial_state(repository)
    original_identity = (repository.root / "identity").read_bytes()
    alternate_identity, alternate_public_blob = openssh_ed25519_identity(b"J" * 32)
    descriptor = _descriptor_bytes(
        tmp_path,
        issued_at=datetime(2026, 8, 31, 8, 59, tzinfo=UTC),
        identity_artifact=alternate_identity,
        identity_public_key_blob=alternate_public_blob,
    )

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert (repository.root / "identity").read_bytes() == original_identity


def test_materializer_accepts_accepted_capability_only_with_reachy_local_input(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(
        tmp_path,
        issued_at=now - timedelta(minutes=1),
        capability_decision="accepted",
        capability_limitations=(),
        ptt_input_mode="reachy_local",
    )

    materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert (
        repository.observe_current_bound_state().deployment.ptt_input_mode
        is PttInputMode.REACHY_LOCAL
    )


def test_materializer_dry_run_validates_without_creating_private_repository(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))

    result = materialize_reachy_a05_commissioning(
        descriptor,
        repository=repository,
        dry_run=True,
    )

    assert result.public_lines()[0] == "reachy-a05-commissioning=validated"
    assert not repository.root.exists()


def test_materializer_rejects_unknown_and_missing_descriptor_facts(tmp_path: Path) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    payload = json.loads(
        _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1)).decode("utf-8")
    )
    payload["ssid"] = "private-network"
    raw_unknown = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload_missing = dict(payload)
    del payload_missing["dispatcher_sha256"]
    del payload_missing["ssid"]
    raw_missing = json.dumps(payload_missing, sort_keys=True, separators=(",", ":")).encode("utf-8")

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(raw_unknown, repository=repository, dry_run=True)
    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(raw_missing, repository=repository, dry_run=True)

    assert not repository.root.exists()


def test_materializer_rejects_contradictory_capability_decision_and_input_mode(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(
        tmp_path,
        issued_at=now - timedelta(minutes=1),
        capability_decision="accepted",
        capability_limitations=("local_input_unavailable",),
        ptt_input_mode="core_terminal_toggle",
    )

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository, dry_run=True)

    assert not repository.root.exists()


def test_reachy_cli_commission_a05_dry_run_has_no_filesystem_effects_or_private_output(
    tmp_path: Path,
) -> None:
    descriptor_path = tmp_path / "commissioning-input.json"
    descriptor_path.write_bytes(_descriptor_bytes(tmp_path, issued_at=datetime.now(UTC)))
    os.chmod(descriptor_path, 0o600)
    repository_root = tmp_path / "private-state"

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "commission-a05",
            "--input",
            str(descriptor_path),
            "--repository-root",
            str(repository_root),
            "--dry-run",
        ],
    )

    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout.startswith("reachy-a05-commissioning=validated\n")
    assert "physical_success=not_claimed\n" in result.stdout
    assert not repository_root.exists()
    for forbidden in (
        "192.168.50.22",
        "owner",
        str(repository_root),
        str(descriptor_path),
        "identity",
        "known_hosts",
        "ssh-ed25519",
        "PRIVATE",
    ):
        assert forbidden not in result.stdout


def test_reachy_cli_commission_a05_publishes_offline_state_with_public_commitments(
    tmp_path: Path,
) -> None:
    descriptor_path = tmp_path / "commissioning-input.json"
    descriptor_path.write_bytes(
        _descriptor_bytes(tmp_path, issued_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    os.chmod(descriptor_path, 0o600)
    repository_root = tmp_path / "private-state"

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "commission-a05",
            "--input",
            str(descriptor_path),
            "--repository-root",
            str(repository_root),
        ],
    )

    repository = ReachyA05CommissioningRepository(repository_root)
    state = repository.observe_current_bound_state()
    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout.startswith("reachy-a05-commissioning=published\n")
    assert state.deployment.status is ReachyA05StateStatus.COMMISSIONED
    assert state.deployment.ptt_input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
    assert (repository_root / "operator-state.json").exists()
    for forbidden in (
        "192.168.50.22",
        "owner",
        str(repository_root),
        str(descriptor_path),
        "identity",
        "known_hosts",
        "ssh-ed25519",
        "PRIVATE",
    ):
        assert forbidden not in result.stdout


def test_reachy_cli_commission_a05_rejects_world_readable_descriptor(
    tmp_path: Path,
) -> None:
    descriptor_path = tmp_path / "commissioning-input.json"
    descriptor_path.write_bytes(
        _descriptor_bytes(tmp_path, issued_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    os.chmod(descriptor_path, 0o644)
    repository_root = tmp_path / "private-state"

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "commission-a05",
            "--input",
            str(descriptor_path),
            "--repository-root",
            str(repository_root),
            "--dry-run",
        ],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-commissioning-rejected\n"
    assert not repository_root.exists()


def test_reachy_cli_commission_a05_rejects_descriptor_beneath_symlinked_parent(
    tmp_path: Path,
) -> None:
    descriptor_parent = tmp_path / "descriptor-parent"
    descriptor_parent.mkdir()
    descriptor_path = descriptor_parent / "commissioning-input.json"
    descriptor_path.write_bytes(
        _descriptor_bytes(tmp_path, issued_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    os.chmod(descriptor_path, 0o600)
    link_parent = tmp_path / "descriptor-link"
    link_parent.symlink_to(descriptor_parent, target_is_directory=True)
    repository_root = tmp_path / "private-state"

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "commission-a05",
            "--input",
            str(link_parent / "commissioning-input.json"),
            "--repository-root",
            str(repository_root),
            "--dry-run",
        ],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-commissioning-rejected\n"
    assert not repository_root.exists()


def test_materializer_rejects_preexisting_artifacts_without_operator_state(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    repository.root.mkdir(mode=0o700)
    existing_identity = b"existing-owner-key-placeholder\n"
    (repository.root / "identity").write_bytes(existing_identity)
    os.chmod(repository.root / "identity", 0o600)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert (repository.root / "identity").read_bytes() == existing_identity
    assert not (repository.root / "known_hosts").exists()
    assert not (repository.root / "operator-state.json").exists()


def test_materializer_rolls_back_artifacts_when_commit_validation_rejects_digest(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(
        tmp_path,
        issued_at=now - timedelta(minutes=1),
        identity_public_key_sha256="9" * 64,
    )

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()
    assert not (repository.root / "operator-state.json").exists()
    assert not tuple(repository.root.glob(".*materializer*.tmp"))


def test_materializer_rolls_back_first_artifact_when_second_replace_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    real_replace = os.replace

    def fail_known_hosts_replace(source: Any, destination: Any) -> None:
        if Path(os.fspath(destination)).name == "known_hosts":
            raise OSError("synthetic interrupted replace")
        real_replace(source, destination)

    monkeypatch.setattr(os, "replace", fail_known_hosts_replace)

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()
    assert not (repository.root / "operator-state.json").exists()
    assert not tuple(repository.root.glob(".*materializer*.tmp"))


def test_materializer_completes_short_artifact_writes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    real_write = os.write
    short_write_count = 0

    def short_first_write(descriptor_fd: int, payload: bytes) -> int:
        nonlocal short_write_count
        if short_write_count == 0 and len(payload) > 1:
            short_write_count += 1
            return real_write(descriptor_fd, payload[:1])
        return real_write(descriptor_fd, payload)

    monkeypatch.setattr(os, "write", short_first_write)

    materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert short_write_count == 1
    assert (repository.root / "identity").read_bytes() == IDENTITY_ARTIFACT
    assert (
        repository.observe_current_bound_state().deployment.status
        is ReachyA05StateStatus.COMMISSIONED
    )


def test_materializer_rejects_descriptor_embedded_private_key_content(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    payload = json.loads(
        _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1)).decode("utf-8")
    )
    payload["operator_note"] = "-----BEGIN OPENSSH PRIVATE KEY-----"
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(raw, repository=repository)

    assert not repository.root.exists()


def test_materializer_rejects_artifact_source_beneath_symlinked_parent(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    payload = json.loads(descriptor.decode("utf-8"))
    link_parent = tmp_path / "input-link"
    link_parent.symlink_to(tmp_path / "inputs", target_is_directory=True)
    payload["identity_source_path"] = str(link_parent / "identity")
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(raw, repository=repository)

    assert not repository.root.exists()


def test_materializer_rejects_repository_root_beneath_symlinked_parent_before_artifacts(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    real_parent = tmp_path / "real-parent"
    real_parent.mkdir()
    link_parent = tmp_path / "repo-link"
    link_parent.symlink_to(real_parent, target_is_directory=True)
    repository = ReachyA05CommissioningRepository(link_parent / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert not (real_parent / "private-state" / "identity").exists()
    assert not (real_parent / "private-state" / "known_hosts").exists()
    assert not (real_parent / "private-state" / "operator-state.json").exists()


def _descriptor_bytes(
    tmp_path: Path,
    *,
    issued_at: datetime,
    identity_artifact: bytes = IDENTITY_ARTIFACT,
    identity_public_key_blob: bytes = IDENTITY_PUBLIC_KEY_BLOB,
    identity_public_key_sha256: str | None = None,
    capability_decision: str = "conditional_mac_key",
    capability_limitations: tuple[str, ...] = ("local_input_unavailable",),
    ptt_input_mode: str = "core_terminal_toggle",
) -> bytes:
    identity_source = tmp_path / "inputs" / "identity"
    known_hosts_source = tmp_path / "inputs" / "known_hosts"
    identity_source.parent.mkdir(exist_ok=True)
    identity_source.write_bytes(identity_artifact)
    known_hosts_source.write_bytes(KNOWN_HOSTS_ARTIFACT)
    os.chmod(identity_source, 0o600)
    os.chmod(known_hosts_source, 0o600)
    expires_at = issued_at + timedelta(hours=2)
    return canonical_mapping_bytes(
        {
            "schema_version": "tuntun.reachy-a05-materializer-input.v1",
            "commissioning_id": "12345678-1234-4678-9234-567812345678",
            "expected_generation": 0,
            "issued_at": _utc_text(issued_at),
            "expires_at": _utc_text(expires_at),
            "boot_identity_sha256": "5" * 64,
            "capability_report_sha256": "6" * 64,
            "capability_decision": capability_decision,
            "capability_limitations": list(capability_limitations),
            "ptt_input_mode": ptt_input_mode,
            "runtime": {
                "python_executable": "/venvs/apps_venv/bin/python3",
                "python_version": "3.12.8",
                "python_abi": "cp312",
                "selected_wheel_tag": "py3-none-any",
                "target_tag_set_sha256": "1" * 64,
                "sdk_version": "1.2.3",
                "sdk_artifact_sha256": "2" * 64,
                "daemon_version": "4.5.6",
                "daemon_artifact_sha256": "3" * 64,
                "runtime_inventory_sha256": "4" * 64,
            },
            "reachy_ipv4": "192.168.50.22",
            "ssh_port": 22,
            "ssh_principal": "owner",
            "remote_home": "/home/owner",
            "identity_source_path": str(identity_source),
            "known_hosts_source_path": str(known_hosts_source),
            "identity_public_key_sha256": (
                hashlib.sha256(identity_public_key_blob).hexdigest()
                if identity_public_key_sha256 is None
                else identity_public_key_sha256
            ),
            "pinned_host_key_sha256": hashlib.sha256(PINNED_HOST_KEY_BLOB).hexdigest(),
            "dispatcher_sha256": "7" * 64,
            "authorized_key_line_sha256": "8" * 64,
        }
    )


def _utc_text(value: datetime) -> str:
    assert value.tzinfo is UTC
    return value.isoformat().replace("+00:00", "Z")
