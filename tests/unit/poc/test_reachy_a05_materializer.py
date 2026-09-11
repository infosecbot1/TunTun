from __future__ import annotations

import hashlib
import json
import os
import stat
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
import tuntun_core.config.secure_paths as secure_paths_module
from tuntun_contracts.base import canonical_bytes, canonical_mapping_bytes
from tuntun_contracts.poc.framing import PttInputMode
from tuntun_core.adapters.reachy.commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05RepositoryError,
)
from tuntun_core.adapters.reachy.deploy_a05 import (
    ReachyA05BundleDescriptor,
    ReachyA05DeploymentError,
    ReachyA05DeploymentService,
)
from tuntun_core.adapters.reachy.materializer import (
    ReachyA05CommissioningMaterializationError,
    ReachyA05PreparationIntentV1,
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
    state_for_repository,
)


def test_materializer_publishes_preparation_intent_without_authoritative_state_or_private_output(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))

    result = materialize_reachy_a05_commissioning(descriptor, repository=repository)

    with pytest.raises(ReachyA05RepositoryError):
        repository.observe_current_bound_state()
    intent = _read_preparation_intent(repository)
    assert intent.authority_state == "preparatory"
    assert intent.deploy_unlock is False
    assert intent.remote_state_observed is False
    assert intent.recovery_proof_observed is False
    assert intent.forced_command_proof_observed is False
    assert intent.ptt_input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
    assert intent.identity_path == str(repository.root / "identity")
    assert intent.known_hosts_path == str(repository.root / "known_hosts")
    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()
    assert not (repository.root / "operator-state.json").exists()
    assert (repository.root / "preparation-intent.json").read_bytes() == canonical_bytes(intent)
    assert result.preparation_intent_sha256 == hashlib.sha256(canonical_bytes(intent)).hexdigest()
    assert result.public_lines() == (
        "reachy-a05-preparation=prepared",
        "authority=preparatory",
        "deploy_unlock=denied",
        f"preparation_intent_sha256={result.preparation_intent_sha256}",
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
        "remote_state_sha256",
        "commissioned",
        "ssh-ed25519",
        "PRIVATE",
    ):
        assert forbidden not in public_text


@pytest.mark.asyncio
async def test_deploy_rejects_materialized_preparation_intent_before_ssh(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    materialize_reachy_a05_commissioning(descriptor, repository=repository)
    intent = _read_preparation_intent(repository)
    bridge = _FailIfDispatchCalledBridge()

    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        await ReachyA05DeploymentService().deploy(
            state=intent,  # type: ignore[arg-type]
            bundle=_deploy_bundle_descriptor(),
            bridge=bridge,  # type: ignore[arg-type]
            operation_id=UUID("71000000-0000-4000-8000-000000000001"),
            input_mode=PttInputMode.CORE_TERMINAL_TOGGLE,
            artifact_bytes=b"{}",
        )

    assert bridge.calls == 0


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

    assert _read_preparation_intent(repository).ptt_input_mode is PttInputMode.REACHY_LOCAL
    with pytest.raises(ReachyA05RepositoryError):
        repository.observe_current_bound_state()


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

    assert result.public_lines()[0] == "reachy-a05-preparation=validated"
    assert not repository.root.exists()


def test_materializer_dry_run_existing_empty_repository_has_zero_filesystem_mutations(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    repository.root.mkdir(mode=0o700)
    os.chmod(repository.root, 0o700)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    before = _directory_snapshot(repository.root)

    result = materialize_reachy_a05_commissioning(
        descriptor,
        repository=repository,
        dry_run=True,
    )

    assert result.public_lines()[0] == "reachy-a05-preparation=validated"
    assert _directory_snapshot(repository.root) == before
    assert not tuple(repository.root.iterdir())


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


@pytest.mark.parametrize("dry_run", [False, True])
def test_materializer_rejects_future_or_expired_descriptor_without_side_effects(
    tmp_path: Path,
    dry_run: bool,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    future_root = tmp_path / "future"
    expired_root = tmp_path / "expired"
    future_root.mkdir()
    expired_root.mkdir()
    descriptors = (
        _descriptor_bytes(future_root, issued_at=now + timedelta(minutes=1)),
        _descriptor_bytes(expired_root, issued_at=now - timedelta(hours=3)),
    )

    for index, descriptor in enumerate(descriptors):
        repository = ReachyA05CommissioningRepository(
            tmp_path / f"private-state-{index}-{dry_run}",
            clock=lambda: now,
        )
        with pytest.raises(ReachyA05CommissioningMaterializationError):
            materialize_reachy_a05_commissioning(
                descriptor,
                repository=repository,
                dry_run=dry_run,
            )

        assert not (repository.root / "preparation-intent.json").exists()
        assert not (repository.root / "operator-state.json").exists()
        assert not (repository.root / "identity").exists()
        assert not (repository.root / "known_hosts").exists()


def test_reachy_cli_commission_a05_dry_run_has_no_filesystem_effects_or_private_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    descriptor_path = tmp_path / "commissioning-input.json"
    descriptor_path.write_bytes(_descriptor_bytes(tmp_path, issued_at=datetime.now(UTC)))
    os.chmod(descriptor_path, 0o600)
    repository_root = tmp_path / "private-state"
    repository = ReachyA05CommissioningRepository(repository_root)
    monkeypatch.setattr(
        "tuntun_core.cli.commands.reachy.build_reachy_a05_commissioning_repository",
        lambda repository_root=None: repository,
    )

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "prepare-a05",
            "--input",
            str(descriptor_path),
            "--dry-run",
        ],
    )

    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout.startswith("reachy-a05-preparation=validated\n")
    assert "authority=preparatory\n" in result.stdout
    assert "deploy_unlock=denied\n" in result.stdout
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


def test_reachy_cli_prepare_a05_dry_run_does_not_construct_physical_runtime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    descriptor_path = tmp_path / "commissioning-input.json"
    descriptor_path.write_bytes(_descriptor_bytes(tmp_path, issued_at=datetime.now(UTC)))
    os.chmod(descriptor_path, 0o600)
    repository_root = tmp_path / "private-state"
    repository = ReachyA05CommissioningRepository(repository_root)
    constructed = False

    def build_runtime() -> object:
        nonlocal constructed
        constructed = True
        raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(
        "tuntun_core.cli.commands.reachy.build_reachy_a05_commissioning_repository",
        lambda repository_root=None: repository,
    )
    monkeypatch.setattr(
        "tuntun_core.cli.commands.reachy.build_reachy_a05_cli_runtime",
        build_runtime,
    )

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "prepare-a05",
            "--input",
            str(descriptor_path),
            "--dry-run",
        ],
    )

    assert result.exit_code == 0
    assert result.stderr == ""
    assert "reachy-a05-preparation=validated\n" in result.stdout
    assert "deploy_unlock=denied\n" in result.stdout
    assert "physical_success=not_claimed\n" in result.stdout
    assert not repository_root.exists()
    assert constructed is False


def test_reachy_cli_commission_a05_publishes_offline_state_with_public_commitments(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    descriptor_path = tmp_path / "commissioning-input.json"
    descriptor_path.write_bytes(
        _descriptor_bytes(tmp_path, issued_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    os.chmod(descriptor_path, 0o600)
    repository_root = tmp_path / "private-state"
    repository = ReachyA05CommissioningRepository(repository_root)
    monkeypatch.setattr(
        "tuntun_core.cli.commands.reachy.build_reachy_a05_commissioning_repository",
        lambda repository_root=None: repository,
    )

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "prepare-a05",
            "--input",
            str(descriptor_path),
        ],
    )

    assert result.exit_code == 0
    assert result.stderr == ""
    assert result.stdout.startswith("reachy-a05-preparation=prepared\n")
    assert "authority=preparatory\n" in result.stdout
    assert "deploy_unlock=denied\n" in result.stdout
    with pytest.raises(ReachyA05RepositoryError):
        repository.observe_current_bound_state()
    intent = _read_preparation_intent(repository)
    assert intent.ptt_input_mode is PttInputMode.CORE_TERMINAL_TOGGLE
    assert intent.deploy_unlock is False
    assert (repository_root / "preparation-intent.json").exists()
    assert not (repository_root / "identity").exists()
    assert not (repository_root / "known_hosts").exists()
    assert not (repository_root / "operator-state.json").exists()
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
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    descriptor_path = tmp_path / "commissioning-input.json"
    descriptor_path.write_bytes(
        _descriptor_bytes(tmp_path, issued_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    os.chmod(descriptor_path, 0o644)
    repository_root = tmp_path / "private-state"
    repository = ReachyA05CommissioningRepository(repository_root)
    monkeypatch.setattr(
        "tuntun_core.cli.commands.reachy.build_reachy_a05_commissioning_repository",
        lambda repository_root=None: repository,
    )

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "prepare-a05",
            "--input",
            str(descriptor_path),
            "--dry-run",
        ],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-preparation-rejected\n"
    assert not repository_root.exists()


@pytest.mark.parametrize("inspection_result", (True, OSError("injected ACL failure")))
def test_reachy_cli_prepare_a05_rejects_unsafe_or_uninspectable_acl_on_input_descriptor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    inspection_result: bool | OSError,
) -> None:
    descriptor_path = tmp_path / "commissioning-input.json"
    descriptor_path.write_bytes(
        _descriptor_bytes(tmp_path, issued_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    os.chmod(descriptor_path, 0o600)
    repository_root = tmp_path / "private-state"
    repository = ReachyA05CommissioningRepository(repository_root)
    monkeypatch.setattr(
        "tuntun_core.cli.commands.reachy.build_reachy_a05_commissioning_repository",
        lambda repository_root=None: repository,
    )
    _install_targeted_acl_inspector(
        monkeypatch,
        target_identity=lambda: _path_identity(descriptor_path),
        inspection_result=inspection_result,
    )

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "prepare-a05",
            "--input",
            str(descriptor_path),
            "--dry-run",
        ],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-preparation-rejected\n"
    assert not repository_root.exists()


def test_reachy_cli_commission_a05_rejects_descriptor_beneath_symlinked_parent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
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
    repository = ReachyA05CommissioningRepository(repository_root)
    monkeypatch.setattr(
        "tuntun_core.cli.commands.reachy.build_reachy_a05_commissioning_repository",
        lambda repository_root=None: repository,
    )

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "prepare-a05",
            "--input",
            str(link_parent / "commissioning-input.json"),
            "--dry-run",
        ],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-preparation-rejected\n"
    assert not repository_root.exists()


def test_reachy_cli_prepare_a05_does_not_expose_repository_root_option() -> None:
    result = CliRunner().invoke(app, ["reachy", "prepare-a05", "--help"])

    assert result.exit_code == 0
    assert "--repository-root" not in result.stdout


def test_reachy_cli_commission_a05_is_absent_until_attended_promotion_exists() -> None:
    result = CliRunner().invoke(app, ["reachy", "commission-a05", "--help"])

    assert result.exit_code != 0
    assert "commission-a05" not in result.stdout


def test_materializer_preserves_preexisting_artifacts_without_operator_state(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    repository.root.mkdir(mode=0o700)
    existing_identity = b"existing-owner-key-placeholder\n"
    (repository.root / "identity").write_bytes(existing_identity)
    os.chmod(repository.root / "identity", 0o600)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))

    result = materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert result.public_lines()[0] == "reachy-a05-preparation=prepared"
    assert (repository.root / "identity").read_bytes() == existing_identity
    assert not (repository.root / "known_hosts").exists()
    assert (repository.root / "preparation-intent.json").exists()
    assert not (repository.root / "operator-state.json").exists()


def test_materializer_creates_missing_nested_repository_parents_on_first_prepare(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    login_home = tmp_path / "login-home"
    login_home.mkdir(mode=0o700)
    os.chmod(login_home, 0o700)
    root = login_home / ".local" / "share" / "tuntun" / "reachy-a05"
    repository = ReachyA05CommissioningRepository(root, clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))

    result = materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert result.public_lines()[0] == "reachy-a05-preparation=prepared"
    assert (root / "preparation-intent.json").exists()
    assert not (root / "identity").exists()
    assert not (root / "known_hosts").exists()
    assert not (root / "operator-state.json").exists()
    for created in (
        login_home / ".local",
        login_home / ".local" / "share",
        login_home / ".local" / "share" / "tuntun",
        root,
    ):
        assert created.is_dir()
        assert stat.S_IMODE(created.stat(follow_symlinks=False).st_mode) == 0o700


def test_materializer_rejects_unsafe_existing_repository_parent_permissions(
    tmp_path: Path,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    login_home = tmp_path / "login-home"
    unsafe_parent = login_home / ".local"
    root_parent = unsafe_parent / "share" / "tuntun"
    root_parent.mkdir(mode=0o700, parents=True)
    os.chmod(login_home, 0o700)
    os.chmod(unsafe_parent, 0o777)
    os.chmod(unsafe_parent / "share", 0o700)
    os.chmod(root_parent, 0o700)
    root = root_parent / "reachy-a05"
    repository = ReachyA05CommissioningRepository(root, clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert not root.exists()
    assert not (root / "preparation-intent.json").exists()
    assert not (root / "operator-state.json").exists()


def test_materializer_rejects_symlink_inserted_for_missing_repository_parent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    login_home = tmp_path / "login-home"
    login_home.mkdir(mode=0o700)
    os.chmod(login_home, 0o700)
    attacker_target = tmp_path / "attacker-target"
    attacker_target.mkdir(mode=0o700)
    os.chmod(attacker_target, 0o700)
    root = login_home / ".local" / "share" / "tuntun" / "reachy-a05"
    repository = ReachyA05CommissioningRepository(root, clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    real_mkdir_at = secure_paths_module._mkdir_directory_at
    race_triggered = False

    def insert_symlink_instead_of_missing_parent(name: str, parent_fd: int) -> None:
        nonlocal race_triggered
        if not race_triggered and name == ".local":
            race_triggered = True
            os.symlink(attacker_target, name, dir_fd=parent_fd)
            raise FileExistsError("synthetic symlink race")
        real_mkdir_at(name, parent_fd)

    monkeypatch.setattr(
        secure_paths_module,
        "_mkdir_directory_at",
        insert_symlink_instead_of_missing_parent,
    )

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert race_triggered is True
    assert (login_home / ".local").is_symlink()
    assert not (attacker_target / "share").exists()
    assert not (root / "preparation-intent.json").exists()
    assert not (root / "operator-state.json").exists()


def test_materializer_rejects_artifact_semantic_commitment_mismatch_without_publishing_intent(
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
    assert not (repository.root / "preparation-intent.json").exists()
    assert not (repository.root / "operator-state.json").exists()
    assert not tuple(repository.root.glob(".*materializer*.tmp"))


@pytest.mark.parametrize("target_name", ("identity", "known_hosts"))
@pytest.mark.parametrize("inspection_result", (True, OSError("injected ACL failure")))
def test_materializer_rejects_unsafe_or_uninspectable_acl_on_private_source_artifact(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    target_name: str,
    inspection_result: bool | OSError,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    target = tmp_path / "inputs" / target_name
    _install_targeted_acl_inspector(
        monkeypatch,
        target_identity=lambda: _path_identity(target),
        inspection_result=inspection_result,
    )

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()
    assert not (repository.root / "preparation-intent.json").exists()
    assert not (repository.root / "operator-state.json").exists()
    assert not tuple(repository.root.glob(".*materializer*.tmp"))


@pytest.mark.parametrize("inspection_result", (True, OSError("injected ACL failure")))
def test_materializer_rejects_unsafe_or_uninspectable_acl_on_existing_preparation_intent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    inspection_result: bool | OSError,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    materialize_reachy_a05_commissioning(descriptor, repository=repository)
    intent_path = repository.root / "preparation-intent.json"
    original_intent = intent_path.read_bytes()
    _install_targeted_acl_inspector(
        monkeypatch,
        target_identity=lambda: _path_identity(intent_path),
        inspection_result=inspection_result,
    )

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert intent_path.read_bytes() == original_intent
    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()
    assert not (repository.root / "operator-state.json").exists()


@pytest.mark.parametrize("inspection_result", (True, OSError("injected ACL failure")))
def test_materializer_rejects_unsafe_or_uninspectable_acl_on_candidate_preparation_temp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    inspection_result: bool | OSError,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    real_fsync = os.fsync
    target_identity: tuple[int, int] | None = None

    def capture_candidate_identity_after_fsync(fd: int) -> None:
        nonlocal target_identity
        real_fsync(fd)
        if target_identity is not None:
            return
        candidates = tuple(repository.root.glob(".preparation-intent.*.tmp"))
        if not candidates:
            return
        target_identity = _path_identity(candidates[0])

    monkeypatch.setattr(os, "fsync", capture_candidate_identity_after_fsync)
    _install_targeted_acl_inspector(
        monkeypatch,
        target_identity=lambda: target_identity,
        inspection_result=inspection_result,
    )

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert target_identity is not None
    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()
    assert not (repository.root / "preparation-intent.json").exists()
    assert not (repository.root / "operator-state.json").exists()
    assert not tuple(repository.root.glob(".preparation-intent.*.tmp"))


def test_materializer_rejects_existing_intent_replaced_after_open_even_when_bytes_match(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    materialize_reachy_a05_commissioning(descriptor, repository=repository)
    intent_path = repository.root / "preparation-intent.json"
    original_intent = intent_path.read_bytes()
    original_identity = _path_identity(intent_path)
    stable_fstats = _install_stable_fstat_until_close(monkeypatch)
    real_read = os.read
    replaced = False

    def replace_intent_name_after_fd_read(fd: int, length: int) -> bytes:
        nonlocal replaced
        chunk = real_read(fd, length)
        if not replaced and _fd_identity(fd) == original_identity:
            stable_fstats[fd] = os.fstat(fd)
            _replace_with_private_copy(intent_path, original_intent)
            replaced = True
        return chunk

    monkeypatch.setattr(os, "read", replace_intent_name_after_fd_read)

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert replaced is True
    assert _path_identity(intent_path) != original_identity
    assert intent_path.read_bytes() == original_intent
    assert not (repository.root / "operator-state.json").exists()


def test_materializer_rejects_candidate_temp_replaced_after_open_even_when_bytes_match(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    stable_fstats = _install_stable_fstat_until_close(monkeypatch)
    real_read = os.read
    replaced = False
    original_identity: tuple[int, int] | None = None

    def replace_candidate_name_after_fd_read(fd: int, length: int) -> bytes:
        nonlocal original_identity, replaced
        chunk = real_read(fd, length)
        if replaced:
            return chunk
        for candidate in repository.root.glob(".preparation-intent.*.tmp"):
            candidate_identity = _path_identity(candidate)
            if _fd_identity(fd) != candidate_identity:
                continue
            original_identity = candidate_identity
            stable_fstats[fd] = os.fstat(fd)
            _replace_with_private_copy(candidate, candidate.read_bytes())
            replaced = True
            break
        return chunk

    monkeypatch.setattr(os, "read", replace_candidate_name_after_fd_read)

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert replaced is True
    assert original_identity is not None
    assert not (repository.root / "preparation-intent.json").exists()
    assert not (repository.root / "operator-state.json").exists()
    assert tuple(repository.root.glob(".preparation-intent.*.tmp"))


def test_materializer_retries_exact_candidate_after_preparation_intent_replace_unknown(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    real_replace = os.replace
    crashed = False

    def replace_then_fail_intent(source: Any, destination: Any, **kwargs: Any) -> None:
        nonlocal crashed
        real_replace(source, destination, **kwargs)
        if not crashed and Path(os.fspath(destination)).name == "preparation-intent.json":
            crashed = True
            raise OSError("synthetic post-commit unknown")

    monkeypatch.setattr(os, "replace", replace_then_fail_intent)

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    monkeypatch.setattr(os, "replace", real_replace)
    result = materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert crashed is True
    assert result.public_lines()[0] == "reachy-a05-preparation=prepared"
    assert (repository.root / "preparation-intent.json").exists()
    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()
    assert not (repository.root / "operator-state.json").exists()
    assert not tuple(repository.root.glob(".*materializer*.tmp"))


def test_materializer_revalidates_absent_authoritative_state_after_intent_publish(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    state_raw = canonical_bytes(state_for_repository(repository))
    real_replace = os.replace
    injected = False

    def replace_then_inject_state(source: Any, destination: Any, **kwargs: Any) -> None:
        nonlocal injected
        real_replace(source, destination, **kwargs)
        if not injected and Path(os.fspath(destination)).name == "preparation-intent.json":
            injected = True
            state_path = repository.root / "operator-state.json"
            state_path.write_bytes(state_raw)
            os.chmod(state_path, 0o600)

    monkeypatch.setattr(os, "replace", replace_then_inject_state)

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert injected is True


def test_materializer_serializes_differing_prepare_attempts_under_repository_lock(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    first_input_root = tmp_path / "first-input"
    second_input_root = tmp_path / "second-input"
    first_input_root.mkdir()
    second_input_root.mkdir()
    second_identity, second_public_blob = openssh_ed25519_identity(b"K" * 32)
    first_descriptor = _descriptor_bytes(
        first_input_root,
        issued_at=now - timedelta(minutes=1),
    )
    second_descriptor = _descriptor_bytes(
        second_input_root,
        issued_at=now - timedelta(minutes=1),
        identity_artifact=second_identity,
        identity_public_key_blob=second_public_blob,
    )
    lock_reentries = _install_non_reentrant_lock_guard(repository, monkeypatch)
    real_replace = os.replace
    interleaved = False
    second_result: object | None = None
    second_error: BaseException | None = None

    def interleave_second_prepare(source: Any, destination: Any, **kwargs: Any) -> None:
        nonlocal interleaved, second_error, second_result
        if not interleaved and Path(os.fspath(destination)).name == "preparation-intent.json":
            interleaved = True
            try:
                second_result = materialize_reachy_a05_commissioning(
                    second_descriptor,
                    repository=repository,
                )
            except BaseException as error:
                second_error = error
        real_replace(source, destination, **kwargs)

    monkeypatch.setattr(os, "replace", interleave_second_prepare)

    first_result = materialize_reachy_a05_commissioning(
        first_descriptor,
        repository=repository,
    )

    intent = _read_preparation_intent(repository)
    assert interleaved is True
    assert lock_reentries() == 1
    assert second_result is None
    assert type(second_error) is ReachyA05CommissioningMaterializationError
    assert (
        first_result.preparation_intent_sha256
        == hashlib.sha256(canonical_bytes(intent)).hexdigest()
    )
    assert intent.identity_public_key_sha256 == hashlib.sha256(IDENTITY_PUBLIC_KEY_BLOB).hexdigest()
    assert not (repository.root / "operator-state.json").exists()


def test_materializer_serializes_attended_state_publication_before_intent_publish(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 8, 31, 9, 0, tzinfo=UTC)
    repository = private_repository(tmp_path, clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    lock_reentries = _install_non_reentrant_lock_guard(repository, monkeypatch)
    real_replace = os.replace
    interleaved = False
    state_error: BaseException | None = None

    def interleave_state_publish(source: Any, destination: Any, **kwargs: Any) -> None:
        nonlocal interleaved, state_error
        if not interleaved and Path(os.fspath(destination)).name == "preparation-intent.json":
            interleaved = True
            try:
                publish_initial_state(repository)
            except BaseException as error:
                state_error = error
        real_replace(source, destination, **kwargs)

    monkeypatch.setattr(os, "replace", interleave_state_publish)

    materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert interleaved is True
    assert lock_reentries() == 1
    assert state_error is not None
    assert (repository.root / "preparation-intent.json").exists()
    assert not (repository.root / "operator-state.json").exists()


@pytest.mark.parametrize("fsync_call_index", [1, 2])
def test_materializer_retries_exact_candidate_after_preparation_intent_fsync_unknown(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    fsync_call_index: int,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    real_fsync = os.fsync
    fsync_calls = 0
    crashed = False

    def crash_once_at_index(fd: int) -> None:
        nonlocal fsync_calls, crashed
        fsync_calls += 1
        if fsync_calls == fsync_call_index and not crashed:
            crashed = True
            raise OSError("synthetic fsync uncertainty")
        real_fsync(fd)

    monkeypatch.setattr(os, "fsync", crash_once_at_index)

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert not tuple(repository.root.glob(".preparation-intent.*.tmp"))
    monkeypatch.setattr(os, "fsync", real_fsync)
    result = materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert crashed is True
    assert result.public_lines()[0] == "reachy-a05-preparation=prepared"
    assert (repository.root / "preparation-intent.json").exists()
    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()
    assert not (repository.root / "operator-state.json").exists()


def test_materializer_rejects_replaced_preparation_temp_before_publish(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    real_fsync = os.fsync
    replaced = False

    def replace_temp_after_file_fsync(fd: int) -> None:
        nonlocal replaced
        real_fsync(fd)
        if replaced:
            return
        candidates = tuple(repository.root.glob(".preparation-intent.*.tmp"))
        if not candidates:
            return
        candidates[0].unlink()
        candidates[0].write_bytes(b'{"schema_version":"foreign"}')
        os.chmod(candidates[0], 0o600)
        replaced = True

    monkeypatch.setattr(os, "fsync", replace_temp_after_file_fsync)

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert replaced is True
    assert not (repository.root / "preparation-intent.json").exists()
    assert tuple(repository.root.glob(".preparation-intent.*.tmp"))
    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()
    assert not (repository.root / "operator-state.json").exists()


def test_materializer_rejects_mutated_preparation_temp_before_publish(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = datetime(2026, 9, 9, 4, 0, tzinfo=UTC)
    repository = ReachyA05CommissioningRepository(tmp_path / "private-state", clock=lambda: now)
    descriptor = _descriptor_bytes(tmp_path, issued_at=now - timedelta(minutes=1))
    real_fsync = os.fsync
    mutated = False

    def mutate_temp_after_file_fsync(fd: int) -> None:
        nonlocal mutated
        real_fsync(fd)
        if mutated:
            return
        candidates = tuple(repository.root.glob(".preparation-intent.*.tmp"))
        if not candidates:
            return
        candidates[0].write_bytes(b'{"schema_version":"foreign"}')
        os.chmod(candidates[0], 0o600)
        mutated = True

    monkeypatch.setattr(os, "fsync", mutate_temp_after_file_fsync)

    with pytest.raises(ReachyA05CommissioningMaterializationError):
        materialize_reachy_a05_commissioning(descriptor, repository=repository)

    assert mutated is True
    assert not (repository.root / "preparation-intent.json").exists()
    assert not tuple(repository.root.glob(".preparation-intent.*.tmp"))
    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()
    assert not (repository.root / "operator-state.json").exists()


def test_materializer_completes_short_preparation_intent_writes(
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
    assert (repository.root / "preparation-intent.json").exists()
    assert not (repository.root / "identity").exists()
    assert not (repository.root / "known_hosts").exists()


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


def _read_preparation_intent(
    repository: ReachyA05CommissioningRepository,
) -> ReachyA05PreparationIntentV1:
    return ReachyA05PreparationIntentV1.model_validate_json(
        (repository.root / "preparation-intent.json").read_bytes()
    )


class _FailIfDispatchCalledBridge:
    def __init__(self) -> None:
        self.calls = 0

    async def dispatch(self, *args: object, **kwargs: object) -> object:
        self.calls += 1
        raise AssertionError("preparation intent must not reach dispatcher")


def _deploy_bundle_descriptor() -> ReachyA05BundleDescriptor:
    artifact_bytes = b"{}"
    artifact_record: dict[str, object] = {
        "path": "manifest.json",
        "size": len(artifact_bytes),
        "sha256": hashlib.sha256(artifact_bytes).hexdigest(),
        "executable": False,
    }
    bundle_sha256 = hashlib.sha256(
        canonical_mapping_bytes(
            {
                "schema_version": "tuntun.reachy-a05-bundle.v1",
                "manifest_sha256": artifact_record["sha256"],
                "artifacts": [artifact_record],
            }
        )
    ).hexdigest()
    return ReachyA05BundleDescriptor.model_validate(
        {
            "schema_version": "tuntun.reachy-a05-bundle.v1",
            "bundle_sha256": bundle_sha256,
            "source_commit": "a" * 40,
            "capability_report_sha256": "6" * 64,
            "commissioning_state_sha256": "d" * 64,
            "runtime_inventory_sha256": "4" * 64,
            "dispatcher_sha256": "7" * 64,
            "archive_sha256": hashlib.sha256(artifact_bytes).hexdigest(),
            "artifact_bytes_sha256": hashlib.sha256(artifact_bytes).hexdigest(),
            "stage_payload": {
                "bundle_sha256": bundle_sha256,
                "artifacts": [artifact_record],
            },
        }
    )


def _install_non_reentrant_lock_guard(
    repository: ReachyA05CommissioningRepository,
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[[], int]:
    real_locked_root = repository._locked_root
    locked = False
    reentries = 0

    @contextmanager
    def guarded_locked_root(*args: Any, **kwargs: Any) -> Iterator[Any]:
        nonlocal locked, reentries
        if locked:
            reentries += 1
            raise PermissionError("synthetic Reachy lock contention")
        locked = True
        try:
            with real_locked_root(*args, **kwargs) as root:
                yield root
        finally:
            locked = False

    monkeypatch.setattr(repository, "_locked_root", guarded_locked_root)
    return lambda: reentries


def _install_targeted_acl_inspector(
    monkeypatch: pytest.MonkeyPatch,
    *,
    target_identity: Callable[[], tuple[int, int] | None],
    inspection_result: bool | OSError,
) -> None:
    real_inspector = secure_paths_module._descriptor_has_unsafe_acl

    def targeted_inspector(
        descriptor: int,
        *,
        reject_default_acl: bool = True,
    ) -> bool:
        metadata = os.fstat(descriptor)
        if (metadata.st_dev, metadata.st_ino) == target_identity():
            if isinstance(inspection_result, OSError):
                raise inspection_result
            return inspection_result
        return real_inspector(descriptor, reject_default_acl=reject_default_acl)

    monkeypatch.setattr(
        secure_paths_module,
        "_descriptor_has_unsafe_acl",
        targeted_inspector,
    )


def _path_identity(path: Path) -> tuple[int, int]:
    metadata = path.stat()
    return (metadata.st_dev, metadata.st_ino)


def _fd_identity(descriptor: int) -> tuple[int, int]:
    metadata = os.fstat(descriptor)
    return (metadata.st_dev, metadata.st_ino)


def _install_stable_fstat_until_close(
    monkeypatch: pytest.MonkeyPatch,
) -> dict[int, os.stat_result]:
    real_fstat = os.fstat
    real_close = os.close
    stable_fstats: dict[int, os.stat_result] = {}

    def fstat_with_stable_targets(descriptor: int) -> os.stat_result:
        if descriptor in stable_fstats:
            return stable_fstats[descriptor]
        return real_fstat(descriptor)

    def close_and_forget_stable_target(descriptor: int) -> None:
        stable_fstats.pop(descriptor, None)
        real_close(descriptor)

    monkeypatch.setattr(os, "fstat", fstat_with_stable_targets)
    monkeypatch.setattr(os, "close", close_and_forget_stable_target)
    return stable_fstats


def _replace_with_private_copy(path: Path, raw: bytes) -> None:
    replacement = path.with_name(f"{path.name}.replacement")
    replacement.write_bytes(raw)
    os.chmod(replacement, 0o600)
    os.replace(replacement, path)


def _directory_snapshot(path: Path) -> tuple[tuple[int, int, int, int, int, int], tuple[str, ...]]:
    metadata = path.stat(follow_symlinks=False)
    return (
        (
            stat.S_IMODE(metadata.st_mode),
            metadata.st_uid,
            metadata.st_gid,
            metadata.st_size,
            metadata.st_mtime_ns,
            metadata.st_ctime_ns,
        ),
        tuple(sorted(child.name for child in path.iterdir())),
    )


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
