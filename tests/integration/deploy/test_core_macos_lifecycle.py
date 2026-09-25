import base64
import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path
from uuid import UUID

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_core.cli.commands import _lifecycle_common as lifecycle_common
from tuntun_core.cli.commands import audit as audit_commands
from tuntun_core.cli.commands import providers as providers_commands
from tuntun_core.cli.commands import service as service_commands
from tuntun_core.cli.commands import storage_probe as storage_commands
from tuntun_core.cli.commands import update as update_commands
from tuntun_core.cli.main import app
from tuntun_core.deploy import lifecycle as lifecycle_module
from tuntun_core.deploy import lifecycle_cli, native_bootstrap
from tuntun_core.deploy.lifecycle import (
    BootstrapApproval,
    BootstrapSeal,
    InstallationError,
    Installer,
    LifecycleJournal,
    PathSecurityError,
    PreflightReport,
    ProductionLifecycleOps,
    ReadinessChecker,
    RecoveryCoordinator,
    ReleaseLayout,
    UpgradeCoordinator,
    VerifiedBootstrapPreflight,
    _issue_test_verified_bootstrap_preflight,
    _run_verified_runtime_command,
    render_launchd_plist,
)
from typer.testing import CliRunner

RELEASE_MANIFEST_TEST_PRIVATE_KEY = Ed25519PrivateKey.from_private_bytes(b"\x01" * 32)
RELEASE_MANIFEST_TEST_PUBLIC_KEY_RAW = RELEASE_MANIFEST_TEST_PRIVATE_KEY.public_key().public_bytes(
    serialization.Encoding.Raw,
    serialization.PublicFormat.Raw,
)
RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256 = hashlib.sha256(
    RELEASE_MANIFEST_TEST_PUBLIC_KEY_RAW
).hexdigest()


class FakeOps:
    def __init__(
        self,
        *,
        readiness_ok: bool = True,
        fail_recovery_stop: bool = False,
    ) -> None:
        self.events: list[str] = []
        self.readiness_ok = readiness_ok
        self.backup_path: Path | None = None
        self.fail_recovery_stop = fail_recovery_stop
        self.stop_calls = 0
        self.resume_calls: list[UUID] = []
        self.recovery_storage_error: Exception | None = None

    def activate_privacy_shield(self) -> None:
        self.events.append("privacy:activate")

    def disable_new_provider_attempts(self) -> None:
        self.events.append("providers:disable-new")

    def drain_provider_calls(self) -> None:
        self.events.append("providers:drain-zero")

    def create_encrypted_backup(self, destination: Path) -> Path:
        self.events.append("backup:create")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text("encrypted-backup\n", encoding="utf-8")
        destination.chmod(0o600)
        self.backup_path = destination
        return destination

    def verify_encrypted_backup(self, backup: Path) -> None:
        self.events.append("backup:verify")
        assert backup == self.backup_path

    def verify_candidate_bundle(self, bundle: Path, version: str, release: Path) -> None:
        self.events.append("bundle:verify")
        release.mkdir(parents=True, mode=0o700)
        if bundle.is_dir():
            for source in sorted(bundle.rglob("*")):
                target = release / source.relative_to(bundle)
                if source.is_dir():
                    target.mkdir(parents=True, mode=0o700, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
                shutil.copy2(source, target)
                target.chmod(0o500 if source.stat().st_mode & 0o111 else 0o400)
        else:
            manifest = release / "manifest.json"
            manifest.write_text(
                f'{{"version":"{version}","bundle":"{bundle.name}"}}\n',
                encoding="utf-8",
            )
            manifest.chmod(0o600)

    def stop_service(self) -> None:
        self.stop_calls += 1
        self.events.append("service:stop")
        if self.fail_recovery_stop and self.stop_calls == 2:
            raise RuntimeError("recovery stop failed")

    def migrate_storage(self) -> None:
        self.events.append("storage:migrate")

    def start_service(self) -> None:
        self.events.append("service:start")

    def check_readiness(self) -> bool:
        self.events.append("readiness:check")
        return self.readiness_ok

    def restore_encrypted_backup(self, backup: Path) -> None:
        self.events.append("backup:restore")
        assert backup == self.backup_path

    def verify_recovery_storage(self) -> None:
        self.events.append("storage:verify")
        if self.recovery_storage_error is not None:
            raise self.recovery_storage_error

    def resume_recovery(self, record_id: UUID) -> None:
        self.resume_calls.append(record_id)
        self.events.append("recovery:resume")

    def prepare_installation_ownership(
        self,
        preflight: object,
        claim: object,
        record_id: UUID,
    ) -> None:
        self.events.append("ownership:prepare")


class _AuthorityOrderingOps(ProductionLifecycleOps):
    def prepare_installation_ownership(
        self,
        preflight: object,
        claim: object,
        record_id: UUID,
    ) -> None:
        assert type(preflight) is VerifiedBootstrapPreflight
        assert claim is None
        assert record_id.int != 0

    def initialize_sqlcipher(self) -> None:
        self._run_candidate_tuntunctl(
            "storage",
            "sqlcipher-init",
            "--path",
            str(self.layout.database),
            "--json",
        )


def _verified_preflight(bundle: Path, version: str = "0.1.0-beta.1") -> VerifiedBootstrapPreflight:
    digest = BootstrapSeal.digest_bundle(bundle)
    return _issue_test_verified_bootstrap_preflight(
        report=PreflightReport(ok=True),
        approval=BootstrapApproval(
            nonce="nonce:synthetic",
            target_id="target:opaque-01",
            candidate_sha256=digest,
            source_policy_sha256="a" * 64,
        ),
        seal=BootstrapSeal(candidate_sha256=digest, version=version, nonce="nonce:synthetic"),
    )


def _release(layout: ReleaseLayout, version: str) -> Path:
    layout.ensure_owner_only_roots()
    release = layout.releases / version
    release.mkdir(parents=True, mode=0o700)
    manifest = release / "manifest.json"
    manifest.write_text(f'{{"version":"{version}"}}\n', encoding="utf-8")
    manifest.chmod(0o600)
    return release


def _runtime_entrypoint_manifest_records(root: Path) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    for relative in native_bootstrap.REQUIRED_LIFECYCLE_ENTRYPOINTS:
        path = root / relative
        payload = path.read_bytes()
        records.append(
            {
                "path": relative,
                "sha256": hashlib.sha256(payload).hexdigest(),
                "size": len(payload),
            }
        )
    return records


def _candidate_bundle(tmp_path: Path, *, executable: bool = False) -> Path:
    bundle = tmp_path / f"candidate-{secretsafe_name(tmp_path)}"
    bundle.mkdir()
    bin_dir = bundle / "bin"
    bin_dir.mkdir(mode=0o700)
    (bundle / "manifest.json").write_text('{"version":"0.1.0-beta.1"}\n', encoding="utf-8")
    (bundle / "manifest.json").chmod(0o600)
    tuntunctl = bin_dir / "tuntunctl"
    tuntunctl.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    tuntunctl.chmod(0o700 if executable else 0o500)
    service = bin_dir / "tuntun-core-service"
    service.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    service.chmod(0o700 if executable else 0o500)
    return bundle


def _current_aware_candidate_bundle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    monkeypatch.setattr(
        native_bootstrap,
        "RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256",
        RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256,
    )
    bundle = tmp_path / f"candidate-current-aware-{secretsafe_name(tmp_path)}"
    bundle.mkdir()
    bin_dir = bundle / "bin"
    bin_dir.mkdir(mode=0o700)
    (bundle / "manifest.json").write_text('{"version":"0.1.0-beta.1"}\n', encoding="utf-8")
    (bundle / "manifest.json").chmod(0o600)
    tuntunctl = bin_dir / "tuntunctl"
    tuntunctl.write_text(
        """#!/bin/sh
set -eu
LOG="${HOME}/lifecycle-commands.log"
CURRENT="${HOME}/Library/Application Support/Tuntun/runtime/current"
printf '%s\\n' "$*" >> "$LOG"
case "$1:$2" in
  authority:keychain-init|storage:sqlcipher-init|storage:verify-migration-graph|audit:genesis|authority:household-ca-init|storage:backup-recipient-init|recovery:verify-ceremony|doctor:preflight|service:probe)
    exit 0
    ;;
  authority:publish-installed|authority:reopen-installed)
    if [ -L "$CURRENT" ]; then
      exit 41
    fi
    exit 0
    ;;
  *)
    exit 44
    ;;
esac
""",
        encoding="utf-8",
    )
    tuntunctl.chmod(0o500)
    service = bin_dir / "tuntun-core-service"
    service.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    service.chmod(0o500)
    launcher = bundle / "native/preflight-bootstrap/preflight-bootstrap"
    launcher.parent.mkdir(parents=True, mode=0o700)
    launcher.write_bytes(b"current-aware native launcher\n")
    launcher.chmod(0o500)
    source_policy = bundle / native_bootstrap.PREFLIGHT_SOURCE_POLICY_RELATIVE_PATH
    source_policy.parent.mkdir(parents=True, mode=0o700)
    source_policy.write_bytes(b'{"schema_version":"tuntun.preflight-source-policy.v1"}\n')
    source_policy.chmod(0o400)
    manifest_payload = {
        "candidate_commit": "1" * 40,
        "candidate_tree": "2" * 40,
        "candidate_version": "0.1.0-beta.1",
        "native_bootstrap_launcher_path": launcher.relative_to(bundle).as_posix(),
        "native_bootstrap_launcher_sha256": hashlib.sha256(launcher.read_bytes()).hexdigest(),
        "preflight_runtime_manifest_sha256": "4" * 64,
        "preflight_runtime_tar_sha256": "5" * 64,
        "release_tag": "v0.1.0-beta.1",
        "runtime_entrypoints": _runtime_entrypoint_manifest_records(bundle),
        "schema_version": "tuntun.release-candidate.manifest.v1",
        "source_policy_sha256": hashlib.sha256(source_policy.read_bytes()).hexdigest(),
    }
    (bundle / native_bootstrap.RELEASE_MANIFEST_NAME).write_bytes(
        _signed_release_manifest_bytes(manifest_payload)
    )
    dist = bundle / "dist"
    dist.mkdir(mode=0o700)
    for filename in ("python_sbom.cdx.json", "npm_sbom.cdx.json"):
        sbom = dist / filename
        sbom.write_bytes(
            json.dumps(
                {
                    "bomFormat": "CycloneDX",
                    "components": [],
                    "specVersion": "1.5",
                    "version": 1,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )
        sbom.chmod(0o400)
    return bundle


def _real_authority_cli_candidate_bundle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    fail_authority_publish: bool = False,
) -> Path:
    monkeypatch.setattr(
        native_bootstrap,
        "RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256",
        RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256,
    )
    bundle = tmp_path / f"candidate-real-authority-{secretsafe_name(tmp_path)}"
    bundle.mkdir()
    bin_dir = bundle / "bin"
    bin_dir.mkdir(mode=0o700)
    repo_root = Path(__file__).resolve().parents[3]
    tuntunctl = bin_dir / "tuntunctl"
    tuntunctl.write_text(
        f"""#!{sys.executable}
from pathlib import Path
from types import SimpleNamespace
import sys

for item in ({str(repo_root / "apps/core/src")!r}, {str(repo_root / "packages/contracts/src")!r}):
    if item not in sys.path:
        sys.path.insert(0, item)

Path.home().joinpath("lifecycle-commands.log").open("a", encoding="utf-8").write(
    " ".join(sys.argv[1:]) + "\\n"
)
if sys.argv[1:3] not in (["authority", "publish-installed"], ["authority", "reopen-installed"]):
    print('{{"ok":true}}')
    raise SystemExit(0)

from tuntun_core.cli.commands import authority as authority_commands
from tuntun_core.deploy import native_bootstrap as candidate_native_bootstrap
from typer.main import get_command


candidate_native_bootstrap.RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256 = (
    {RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256!r}
)


def fake_installed_approval(*, mode, home, container=None):
    if container is None:
        raise RuntimeError("container required")
    if {fail_authority_publish!r}:
        raise RuntimeError("forced authority publish failure")
    current = home / "Library/Application Support/Tuntun/runtime/current"
    if current.exists() or current.is_symlink():
        raise RuntimeError("current must be absent during candidate authority bootstrap")
    return SimpleNamespace(
        target_id="target:approved01",
        approval_commitment_sha256="7" * 64,
        source_policy_sha256="8" * 64,
        execution_closure={{"platform_id": "darwin-arm64", "python_sha256": "9" * 64}},
    )


authority_commands._production_installed_approval = fake_installed_approval
raise SystemExit(
    get_command(authority_commands.authority_app).main(
        args=sys.argv[2:],
        prog_name="tuntunctl authority",
    )
)
""",
        encoding="utf-8",
    )
    tuntunctl.chmod(0o500)
    service = bin_dir / "tuntun-core-service"
    service.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    service.chmod(0o500)
    launcher = bundle / "native/preflight-bootstrap/preflight-bootstrap"
    launcher.parent.mkdir(parents=True, mode=0o700)
    launcher.write_bytes(b"real authority native launcher\n")
    launcher.chmod(0o500)
    source_policy = bundle / native_bootstrap.PREFLIGHT_SOURCE_POLICY_RELATIVE_PATH
    source_policy.parent.mkdir(parents=True, mode=0o700)
    source_policy.write_bytes(b'{"schema_version":"tuntun.preflight-source-policy.v1"}\n')
    source_policy.chmod(0o400)
    manifest_payload = {
        "candidate_commit": "1" * 40,
        "candidate_tree": "2" * 40,
        "candidate_version": "0.1.0-beta.1",
        "native_bootstrap_launcher_path": launcher.relative_to(bundle).as_posix(),
        "native_bootstrap_launcher_sha256": hashlib.sha256(launcher.read_bytes()).hexdigest(),
        "preflight_runtime_manifest_sha256": "4" * 64,
        "preflight_runtime_tar_sha256": "5" * 64,
        "release_tag": "v0.1.0-beta.1",
        "runtime_entrypoints": _runtime_entrypoint_manifest_records(bundle),
        "schema_version": "tuntun.release-candidate.manifest.v1",
        "source_policy_sha256": hashlib.sha256(source_policy.read_bytes()).hexdigest(),
    }
    (bundle / native_bootstrap.RELEASE_MANIFEST_NAME).write_bytes(
        _signed_release_manifest_bytes(manifest_payload)
    )
    dist = bundle / "dist"
    dist.mkdir(mode=0o700)
    for filename in ("python_sbom.cdx.json", "npm_sbom.cdx.json"):
        sbom = dist / filename
        sbom.write_bytes(
            json.dumps(
                {
                    "bomFormat": "CycloneDX",
                    "components": [],
                    "specVersion": "1.5",
                    "version": 1,
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        )
        sbom.chmod(0o400)
    return bundle


def _run_candidate_authority_command_with_bootstrap_context(
    candidate: Path,
    argv: tuple[str, ...],
    *,
    candidate_context_path: Path | None = None,
    executable_path: Path | None = None,
    manifest_sha256: str | None = None,
) -> subprocess.CompletedProcess[str]:
    runtime_path = candidate if candidate_context_path is None else candidate_context_path
    manifest_digest = (
        hashlib.sha256(
            (candidate / native_bootstrap.RELEASE_MANIFEST_NAME).read_bytes()
        ).hexdigest()
        if manifest_sha256 is None
        else manifest_sha256
    )
    root_fd = os.open(candidate, os.O_RDONLY | os.O_DIRECTORY)
    executable_fd = _open_verified_runtime_test_executable(
        candidate / "bin/tuntunctl" if executable_path is None else executable_path
    )
    try:
        os.set_inheritable(root_fd, True)
        os.set_inheritable(executable_fd, True)
        descriptor_path = f"/dev/fd/{executable_fd}"
        command = lifecycle_module._descriptor_execution_argv(
            executable_fd,
            descriptor_path,
            (
                *argv,
                "--bootstrap-candidate-runtime",
                str(runtime_path),
                "--bootstrap-candidate-runtime-fd",
                str(root_fd),
                "--bootstrap-candidate-manifest-sha256",
                manifest_digest,
                "--json",
            ),
        )
        return subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
            pass_fds=(root_fd, executable_fd),
            env={"HOME": str(candidate.parents[5]), "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin"},
        )
    finally:
        os.close(root_fd)
        os.close(executable_fd)


def _open_verified_runtime_test_executable(path: Path) -> int:
    return lifecycle_module._open_verified_regular_file(path, executable=True, owner_only=True)


def secretsafe_name(path: Path) -> str:
    return str(abs(hash(path)))[:8]


def _signed_release_manifest_bytes(payload: dict[str, object]) -> bytes:
    payload_raw = canonical_mapping_bytes(payload)
    signature = RELEASE_MANIFEST_TEST_PRIVATE_KEY.sign(
        native_bootstrap.RELEASE_MANIFEST_SIGNATURE_DOMAIN + payload_raw
    )
    return canonical_mapping_bytes(
        {
            "payload": payload,
            "release_key_id": native_bootstrap.RELEASE_MANIFEST_SIGNER_KEY_ID,
            "release_public_key_b64": base64.b64encode(RELEASE_MANIFEST_TEST_PUBLIC_KEY_RAW).decode(
                "ascii"
            ),
            "signature_b64": base64.b64encode(signature).decode("ascii"),
        }
    )


def _signed_candidate_bundle(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    include_sboms: bool = True,
) -> Path:
    monkeypatch.setattr(
        native_bootstrap,
        "RELEASE_MANIFEST_SIGNER_PUBLIC_KEY_SHA256",
        RELEASE_MANIFEST_TEST_PUBLIC_KEY_SHA256,
    )
    bundle = tmp_path / f"signed-candidate-{secretsafe_name(tmp_path)}"
    bundle.mkdir()
    bin_dir = bundle / "bin"
    bin_dir.mkdir(mode=0o700)
    for name, body in (
        ("tuntunctl", b"#!/bin/sh\nexit 0\n"),
        ("tuntun-core-service", b"#!/bin/sh\nexit 0\n"),
    ):
        entrypoint = bin_dir / name
        entrypoint.write_bytes(body)
        entrypoint.chmod(0o500)
    launcher = bundle / "native/preflight-bootstrap/preflight-bootstrap"
    launcher.parent.mkdir(parents=True, mode=0o700)
    launcher.write_bytes(b"manifest-bound native launcher\n")
    launcher.chmod(0o500)
    source_policy = bundle / native_bootstrap.PREFLIGHT_SOURCE_POLICY_RELATIVE_PATH
    source_policy.parent.mkdir(parents=True, mode=0o700)
    source_policy.write_bytes(b'{"schema_version":"tuntun.preflight-source-policy.v1"}\n')
    source_policy.chmod(0o400)
    manifest_payload = {
        "candidate_commit": "1" * 40,
        "candidate_tree": "2" * 40,
        "candidate_version": "0.1.0-beta.1",
        "native_bootstrap_launcher_path": launcher.relative_to(bundle).as_posix(),
        "native_bootstrap_launcher_sha256": hashlib.sha256(launcher.read_bytes()).hexdigest(),
        "preflight_runtime_manifest_sha256": "4" * 64,
        "preflight_runtime_tar_sha256": "5" * 64,
        "release_tag": "v0.1.0-beta.1",
        "runtime_entrypoints": _runtime_entrypoint_manifest_records(bundle),
        "schema_version": "tuntun.release-candidate.manifest.v1",
        "source_policy_sha256": hashlib.sha256(source_policy.read_bytes()).hexdigest(),
    }
    (bundle / native_bootstrap.RELEASE_MANIFEST_NAME).write_bytes(
        _signed_release_manifest_bytes(manifest_payload)
    )
    if include_sboms:
        dist = bundle / "dist"
        dist.mkdir(mode=0o700)
        for filename in ("python_sbom.cdx.json", "npm_sbom.cdx.json"):
            sbom = dist / filename
            sbom.write_bytes(
                json.dumps(
                    {
                        "bomFormat": "CycloneDX",
                        "components": [],
                        "specVersion": "1.5",
                        "version": 1,
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            )
            sbom.chmod(0o400)
    return bundle


def test_release_layout_uses_owner_only_macos_paths(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)

    assert layout.root == tmp_path / "Library/Application Support/Tuntun"
    assert layout.releases == layout.root / "runtime/releases"
    assert layout.current == layout.root / "runtime/current"
    assert layout.data == layout.root / "data"
    assert layout.models == layout.root / "models"
    assert layout.backups == layout.data / "backups"
    assert layout.launch_agent == tmp_path / "Library/LaunchAgents/com.tuntun.core.plist"

    layout.ensure_owner_only_roots()

    for path in (
        layout.root,
        layout.runtime,
        layout.releases,
        layout.data,
        layout.models,
        layout.backups,
    ):
        assert path.is_dir()
        assert path.stat().st_mode & 0o777 == 0o700


def test_core_package_exposes_all_deployment_entry_points() -> None:
    root = Path(__file__).resolve().parents[3]
    metadata = tomllib.loads((root / "apps/core/pyproject.toml").read_text(encoding="utf-8"))

    scripts = metadata["project"]["scripts"]
    assert {
        "tuntunctl": "tuntun_core.cli.main:app",
        "tuntun-core-service": "tuntun_core.deploy.lifecycle:service_main",
        "tuntun-lifecycle-bootstrap": "tuntun_core.deploy.lifecycle_cli:main",
    }.items() <= scripts.items()


@pytest.mark.parametrize(
    "argv",
    [
        ("authority", "keychain-init", "--json"),
        ("authority", "publish-installed", "--json"),
        ("authority", "reopen-installed", "--json"),
        ("authority", "household-ca-init", "--json"),
        ("providers", "disable-new", "--json"),
        ("providers", "drain", "--timeout-seconds", "1", "--json"),
        ("doctor", "preflight", "--mode", "verify-installed", "--json"),
        ("storage", "sqlcipher-init", "--path", "/tmp/tuntun.db", "--json"),
        ("storage", "backup-recipient-init", "--json"),
        ("storage", "backup", "--destination", "/tmp/tuntun.tuntunbak", "--json"),
        ("storage", "verify-backup", "--backup", "/tmp/tuntun.tuntunbak", "--json"),
        ("storage", "restore", "--backup", "/tmp/tuntun.tuntunbak", "--json"),
        ("storage", "migrate", "--json"),
        ("storage", "verify-migration-graph", "--json"),
        ("audit", "genesis", "--json"),
        ("audit", "verify", "--json"),
        ("recovery", "verify-ceremony", "--json"),
        ("service", "ready", "--json"),
        ("service", "probe", "privacy", "--json"),
        ("service", "verify-protocol", "--json"),
    ],
)
def test_tuntunctl_deployment_command_surfaces_exist_and_fail_closed(
    argv: tuple[str, ...],
    tmp_path: Path,
) -> None:
    runner = CliRunner()

    result = runner.invoke(
        app,
        list(argv),
        env={
            "HOME": str(tmp_path),
            "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring",
        },
    )

    assert result.exit_code != 2, result.output
    if result.exit_code != 0:
        expected_exit_code = 78 if argv[:2] == ("doctor", "preflight") else 70
        assert result.exit_code == expected_exit_code
        assert "unavailable" in result.output or "failed" in result.output


def test_storage_migration_graph_rejects_non_linear_edge(tmp_path: Path) -> None:
    versions = tmp_path / "versions"
    versions.mkdir()
    revisions = (
        ("0001_foundation.py", "0001_foundation", None),
        (
            "0002_profiles_consent_enrollment.py",
            "0002_profiles_consent_enrollment",
            "0001_foundation",
        ),
        (
            "0003_biometric_template_enrollment_binding.py",
            "0003_biometric_template_enrollment_binding",
            "0002_profiles_consent_enrollment",
        ),
        (
            "0004_authentication.py",
            "0004_authentication",
            "0003_biometric_template_enrollment_binding",
        ),
        ("0005_memory.py", "0005_memory", "0004_authentication"),
        ("0006_timers.py", "0006_timers", "0005_memory"),
        ("0007_privacy_post_response_jobs.py", "0007_privacy_post_response_jobs", "0006_timers"),
        (
            "0008_prepared_mutations.py",
            "0008_prepared_mutations",
            "0007_privacy_post_response_jobs",
        ),
        ("0009_lifecycle_action_results.py", "0009_lifecycle_action_results", "0006_timers"),
    )
    for filename, revision, down_revision in revisions:
        (versions / filename).write_text(
            "\n".join(
                (
                    f"revision = {revision!r}",
                    f"down_revision = {down_revision!r}",
                    "branch_labels = None",
                    "depends_on = None",
                )
            ),
            encoding="utf-8",
        )

    with pytest.raises(InstallationError, match="phase1 migration graph mismatch"):
        storage_commands._verify_linear_migration_graph(versions)


def test_storage_migration_graph_accepts_packaged_current_authoritative_head() -> None:
    root = Path(__file__).resolve().parents[3]

    assert (
        storage_commands._verify_linear_migration_graph(root / "apps/core/migrations/versions")
        == "0026_owner_lockout_transaction"
    )


def test_storage_migration_graph_derives_newer_linear_authoritative_heads(tmp_path: Path) -> None:
    versions = tmp_path / "versions"
    versions.mkdir()
    previous: str | None = None
    for number in range(1, 13):
        revision = f"{number:04d}_migration"
        (versions / f"{revision}.py").write_text(
            "\n".join(
                (
                    f"revision = {revision!r}",
                    f"down_revision = {previous!r}",
                    "branch_labels = None",
                    "depends_on = None",
                )
            ),
            encoding="utf-8",
        )
        previous = revision

    assert storage_commands._verify_linear_migration_graph(versions) == "0012_migration"


def test_production_candidate_bundle_rejects_unsigned_bundle_before_materialization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _candidate_bundle(tmp_path)
    materialized: list[tuple[Path, Path]] = []

    def materialize(bundle_path: Path, release_path: Path) -> None:
        materialized.append((bundle_path, release_path))
        raise AssertionError("unsigned bundle was materialized")

    monkeypatch.setattr(lifecycle_module, "_materialize_bundle", materialize)

    with pytest.raises(InstallationError, match="candidate verification failed"):
        ProductionLifecycleOps(layout).verify_candidate_bundle(
            bundle,
            "0.1.0-beta.1",
            layout.release_path("0.1.0-beta.1"),
        )

    assert materialized == []


def test_production_candidate_bundle_rejects_manifest_hash_drift_before_materialization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _signed_candidate_bundle(tmp_path, monkeypatch)
    launcher = bundle / "native/preflight-bootstrap/preflight-bootstrap"
    launcher.chmod(0o600)
    launcher.write_bytes(b"tampered after signing\n")
    launcher.chmod(0o500)
    materialized: list[tuple[Path, Path]] = []

    def materialize(bundle_path: Path, release_path: Path) -> None:
        materialized.append((bundle_path, release_path))
        raise AssertionError("hash-drifted bundle was materialized")

    monkeypatch.setattr(lifecycle_module, "_materialize_bundle", materialize)

    with pytest.raises(InstallationError, match="candidate verification failed"):
        ProductionLifecycleOps(layout).verify_candidate_bundle(
            bundle,
            "0.1.0-beta.1",
            layout.release_path("0.1.0-beta.1"),
        )

    assert materialized == []


def test_production_candidate_bundle_rejects_tuntunctl_tamper_before_materialization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _signed_candidate_bundle(tmp_path, monkeypatch)
    tuntunctl = bundle / "bin/tuntunctl"
    tuntunctl.chmod(0o600)
    tuntunctl.write_bytes(b"#!/bin/sh\nexit 42\n")
    tuntunctl.chmod(0o500)
    materialized: list[tuple[Path, Path]] = []

    def materialize(bundle_path: Path, release_path: Path) -> None:
        materialized.append((bundle_path, release_path))
        raise AssertionError("entrypoint-tampered bundle was materialized")

    monkeypatch.setattr(lifecycle_module, "_materialize_bundle", materialize)

    with pytest.raises(InstallationError, match="candidate verification failed"):
        ProductionLifecycleOps(layout).verify_candidate_bundle(
            bundle,
            "0.1.0-beta.1",
            layout.release_path("0.1.0-beta.1"),
        )

    assert materialized == []


def test_production_candidate_bundle_rejects_symlinked_entrypoint_directory_before_materialization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _signed_candidate_bundle(tmp_path, monkeypatch)
    outside_bin = tmp_path / "outside-bin"
    outside_bin.mkdir(mode=0o700)
    for name in native_bootstrap.REQUIRED_LIFECYCLE_ENTRYPOINTS:
        source = bundle / name
        target = outside_bin / Path(name).name
        shutil.copy2(source, target)
        target.chmod(0o500)
    shutil.rmtree(bundle / "bin")
    (bundle / "bin").symlink_to(outside_bin, target_is_directory=True)
    materialized: list[tuple[Path, Path]] = []

    def materialize(bundle_path: Path, release_path: Path) -> None:
        materialized.append((bundle_path, release_path))
        raise AssertionError("symlinked entrypoint directory was materialized")

    monkeypatch.setattr(lifecycle_module, "_materialize_bundle", materialize)

    with pytest.raises(InstallationError, match="candidate verification failed"):
        ProductionLifecycleOps(layout).verify_candidate_bundle(
            bundle,
            "0.1.0-beta.1",
            layout.release_path("0.1.0-beta.1"),
        )

    assert materialized == []


def test_production_candidate_bundle_rejects_core_service_tamper_after_materialization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _signed_candidate_bundle(tmp_path, monkeypatch)
    release = layout.release_path("0.1.0-beta.1")

    def materialize(bundle_path: Path, release_path: Path) -> None:
        lifecycle_module._copy_bundle_directory(bundle_path, release_path)
        service = release_path / "bin/tuntun-core-service"
        service.chmod(0o600)
        service.write_bytes(b"#!/bin/sh\nexit 43\n")
        service.chmod(0o500)

    monkeypatch.setattr(lifecycle_module, "_materialize_bundle", materialize)

    with pytest.raises(InstallationError, match="candidate verification failed"):
        ProductionLifecycleOps(layout).verify_candidate_bundle(
            bundle,
            "0.1.0-beta.1",
            release,
        )


def test_production_candidate_bundle_rejects_missing_sbom_before_materialization(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _signed_candidate_bundle(tmp_path, monkeypatch, include_sboms=False)
    materialized: list[tuple[Path, Path]] = []

    def materialize(bundle_path: Path, release_path: Path) -> None:
        materialized.append((bundle_path, release_path))
        raise AssertionError("bundle without SBOMs was materialized")

    monkeypatch.setattr(lifecycle_module, "_materialize_bundle", materialize)

    with pytest.raises(InstallationError, match="candidate verification failed"):
        ProductionLifecycleOps(layout).verify_candidate_bundle(
            bundle,
            "0.1.0-beta.1",
            layout.release_path("0.1.0-beta.1"),
        )

    assert materialized == []


def test_production_candidate_bundle_materializes_only_after_signed_hash_sbom_verification(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _signed_candidate_bundle(tmp_path, monkeypatch)
    release = layout.release_path("0.1.0-beta.1")

    ProductionLifecycleOps(layout).verify_candidate_bundle(bundle, "0.1.0-beta.1", release)

    assert (release / native_bootstrap.RELEASE_MANIFEST_NAME).is_file()


def test_clean_install_accepts_real_packaged_migration_graph_gate(tmp_path: Path) -> None:
    class RealGraphOps(FakeOps):
        def verify_migration_graph(self) -> None:
            self.events.append("database:head:verify")
            storage_commands._verify_linear_migration_graph(
                Path(__file__).resolve().parents[3] / "apps/core/migrations/versions"
            )

    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _candidate_bundle(tmp_path)
    ops = RealGraphOps()

    installed = Installer(layout, ops).install_verified(
        bundle,
        "0.1.0-beta.1",
        _verified_preflight(bundle),
    )

    assert installed == layout.current.resolve(strict=True)
    assert "database:head:verify" in ops.events


def test_upgrade_accepts_real_packaged_migration_graph_gate(tmp_path: Path) -> None:
    class RealGraphOps(FakeOps):
        def verify_installed_preflight(self, mode: str = "upgrade") -> None:
            assert mode == "upgrade"
            self.events.append("preflight")

        def verify_candidate_migration_graph(self) -> None:
            self.events.append("candidate:migration:graph")
            storage_commands._verify_linear_migration_graph(
                Path(__file__).resolve().parents[3] / "apps/core/migrations/versions"
            )

        def verify_candidate_protocol_compatibility(self) -> None:
            self.events.append("candidate:protocol:compatibility")

        def verify_protocol(self) -> None:
            self.events.append("protocol:verify")

    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    bundle = _candidate_bundle(tmp_path)
    ops = RealGraphOps()

    assert UpgradeCoordinator(layout, ops).apply(bundle, "0.1.0-beta.1") == "0.1.0-beta.1"
    assert "candidate:migration:graph" in ops.events


def test_clean_install_publishes_and_reopens_installed_authority_before_side_effects(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lifecycle_module, "owner_home", lambda: tmp_path)
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _current_aware_candidate_bundle(tmp_path, monkeypatch)
    ops = _AuthorityOrderingOps(layout)
    monkeypatch.setattr(ops, "start_service", lambda: None)
    monkeypatch.setattr(ops, "stop_service", lambda: None)
    monkeypatch.setattr(ops, "check_readiness", lambda: True)
    monkeypatch.setattr(ops, "verify_installed_preflight", lambda: None)
    commands_log = tmp_path / "lifecycle-commands.log"
    preflight = _verified_preflight(bundle)

    installed = Installer(layout, ops).install_verified(bundle, "0.1.0-beta.1", preflight)

    assert installed == layout.current.resolve(strict=True)
    commands = commands_log.read_text(encoding="utf-8").splitlines()
    assert any(
        command.startswith("authority publish-installed --bootstrap-candidate-runtime ")
        and command.endswith(" --json")
        for command in commands
    )
    assert any(
        command.startswith("authority reopen-installed --bootstrap-candidate-runtime ")
        and command.endswith(" --json")
        for command in commands
    )
    record = LifecycleJournal(layout).latest()
    assert record is not None
    completed = [item["name"] for item in record.steps if item["state"] == "completed"]
    assert completed.index("bundle:verify") < completed.index("installed_authority:material")
    publish = completed.index("installed_authority:publish")
    reopen = completed.index("installed_authority:reopen")
    assert completed.index("installed_authority:material") < publish < reopen
    assert completed.index("keychain:init") < completed.index("ownership:prepare")
    assert completed.index("ownership:prepare") < completed.index("sqlcipher:init")
    for side_effect in (
        "keychain:init",
        "sqlcipher:init",
        "database:head:verify",
        "audit_genesis:init",
        "household_ca:init",
        "backup_recipient:init",
        "recovery:ceremony",
        "launch_agent:install",
        "link:switch",
        "service:load",
    ):
        assert reopen < completed.index(side_effect)


def test_clean_install_authority_bootstrap_uses_candidate_runtime_before_current_exists(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lifecycle_module, "owner_home", lambda: tmp_path)
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _real_authority_cli_candidate_bundle(tmp_path, monkeypatch)
    ops = _AuthorityOrderingOps(layout)
    monkeypatch.setattr(ops, "start_service", lambda: None)
    monkeypatch.setattr(ops, "stop_service", lambda: None)
    monkeypatch.setattr(ops, "check_readiness", lambda: True)
    monkeypatch.setattr(ops, "verify_installed_preflight", lambda: None)
    preflight = _verified_preflight(bundle)
    assert not os.path.lexists(layout.current)

    installed = Installer(layout, ops).install_verified(bundle, "0.1.0-beta.1", preflight)

    assert installed == layout.current.resolve(strict=True)
    assert layout.current.is_symlink()
    commands = (tmp_path / "lifecycle-commands.log").read_text(encoding="utf-8").splitlines()
    assert any(
        command.startswith("authority publish-installed --bootstrap-candidate-runtime ")
        and command.endswith(" --json")
        for command in commands
    )
    assert any(
        command.startswith("authority reopen-installed --bootstrap-candidate-runtime ")
        and command.endswith(" --json")
        for command in commands
    )


def test_clean_install_authority_publish_failure_rolls_back_before_current_exists(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lifecycle_module, "owner_home", lambda: tmp_path)
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _real_authority_cli_candidate_bundle(
        tmp_path,
        monkeypatch,
        fail_authority_publish=True,
    )
    ops = ProductionLifecycleOps(layout)
    monkeypatch.setattr(ops, "start_service", lambda: None)
    monkeypatch.setattr(ops, "stop_service", lambda: None)
    monkeypatch.setattr(ops, "check_readiness", lambda: True)
    monkeypatch.setattr(ops, "verify_installed_preflight", lambda: None)
    preflight = _verified_preflight(bundle)
    assert not os.path.lexists(layout.current)

    with pytest.raises(InstallationError, match="candidate lifecycle command failed"):
        Installer(layout, ops).install_verified(bundle, "0.1.0-beta.1", preflight)

    assert not os.path.lexists(layout.current)
    assert not layout.release_path("0.1.0-beta.1").exists()
    commands = (tmp_path / "lifecycle-commands.log").read_text(encoding="utf-8").splitlines()
    assert any(
        command.startswith("authority publish-installed --bootstrap-candidate-runtime ")
        and command.endswith(" --json")
        for command in commands
    )
    record = LifecycleJournal(layout).latest()
    assert record is not None
    assert record.state == "recovered"
    failed = [item["name"] for item in record.steps if item["state"] == "failed"]
    assert failed == ["installed_authority:publish"]
    completed = [item["name"] for item in record.steps if item["state"] == "completed"]
    assert completed == ["roots:init", "bundle:verify", "installed_authority:material"]
    assert "link:switch" not in completed
    assert "keychain:init" not in completed


def test_authority_publish_rejects_bootstrap_candidate_path_without_fd_execution(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lifecycle_module, "owner_home", lambda: tmp_path)
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _real_authority_cli_candidate_bundle(tmp_path, monkeypatch)
    lifecycle_module._copy_bundle_directory(bundle, layout.release_path("0.1.0-beta.1"))
    candidate = layout.release_path("0.1.0-beta.1")
    manifest_sha256 = hashlib.sha256(
        (candidate / native_bootstrap.RELEASE_MANIFEST_NAME).read_bytes()
    ).hexdigest()
    root_fd = os.open(candidate, os.O_RDONLY | os.O_DIRECTORY)
    try:
        result = CliRunner().invoke(
            app,
            [
                "authority",
                "publish-installed",
                "--bootstrap-candidate-runtime",
                str(candidate),
                "--bootstrap-candidate-runtime-fd",
                str(root_fd),
                "--bootstrap-candidate-manifest-sha256",
                manifest_sha256,
                "--json",
            ],
            env={"HOME": str(tmp_path)},
        )
    finally:
        os.close(root_fd)

    assert result.exit_code == 70, result.output
    assert "trusted bootstrap unavailable" in result.output


def test_authority_publish_without_bootstrap_still_requires_current_runtime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lifecycle_common, "owner_home", lambda: tmp_path)

    result = CliRunner().invoke(
        app,
        ["authority", "publish-installed", "--json"],
        env={"HOME": str(tmp_path)},
    )

    assert result.exit_code == 70, result.output
    assert "installed runtime unavailable" in result.output


def test_authority_publish_rejects_arbitrary_bootstrap_candidate_runtime_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lifecycle_module, "owner_home", lambda: tmp_path)
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _real_authority_cli_candidate_bundle(tmp_path, monkeypatch)
    lifecycle_module._copy_bundle_directory(bundle, layout.release_path("0.1.0-beta.1"))
    candidate = layout.release_path("0.1.0-beta.1")
    arbitrary = tmp_path / "unrelated-runtime"
    arbitrary.mkdir(mode=0o700)

    result = _run_candidate_authority_command_with_bootstrap_context(
        candidate,
        ("authority", "publish-installed"),
        candidate_context_path=arbitrary,
    )

    assert result.returncode == 70, result.stderr + result.stdout
    assert "trusted bootstrap unavailable" in result.stderr


def test_authority_publish_rejects_symlink_bootstrap_candidate_runtime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lifecycle_module, "owner_home", lambda: tmp_path)
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _real_authority_cli_candidate_bundle(tmp_path, monkeypatch)
    lifecycle_module._copy_bundle_directory(bundle, layout.release_path("0.1.0-beta.1"))
    candidate = layout.release_path("0.1.0-beta.1")
    symlink = tmp_path / "candidate-link"
    symlink.symlink_to(candidate)

    result = _run_candidate_authority_command_with_bootstrap_context(
        candidate,
        ("authority", "publish-installed"),
        candidate_context_path=symlink,
    )

    assert result.returncode == 70, result.stderr + result.stdout
    assert "trusted bootstrap unavailable" in result.stderr


def test_authority_publish_rejects_symlinked_bootstrap_entrypoint_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lifecycle_module, "owner_home", lambda: tmp_path)
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _real_authority_cli_candidate_bundle(tmp_path, monkeypatch)
    lifecycle_module._copy_bundle_directory(bundle, layout.release_path("0.1.0-beta.1"))
    candidate = layout.release_path("0.1.0-beta.1")
    outside_bin = tmp_path / "outside-bootstrap-bin"
    outside_bin.mkdir(mode=0o700)
    for name in native_bootstrap.REQUIRED_LIFECYCLE_ENTRYPOINTS:
        source = candidate / name
        target = outside_bin / Path(name).name
        shutil.copy2(source, target)
        target.chmod(0o500)
    shutil.rmtree(candidate / "bin")
    (candidate / "bin").symlink_to(outside_bin, target_is_directory=True)

    result = _run_candidate_authority_command_with_bootstrap_context(
        candidate,
        ("authority", "publish-installed"),
        executable_path=outside_bin / "tuntunctl",
    )

    assert result.returncode == 70, result.stderr + result.stdout
    assert "trusted bootstrap unavailable" in result.stderr


def test_authority_publish_rejects_swapped_bootstrap_candidate_runtime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lifecycle_module, "owner_home", lambda: tmp_path)
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _real_authority_cli_candidate_bundle(tmp_path, monkeypatch)
    lifecycle_module._copy_bundle_directory(bundle, layout.release_path("0.1.0-beta.1"))
    candidate = layout.release_path("0.1.0-beta.1")
    original = candidate.with_name("original-candidate")
    candidate.rename(original)
    lifecycle_module._copy_bundle_directory(bundle, candidate)
    swapped_tuntunctl = candidate / "bin/tuntunctl"
    swapped_tuntunctl.chmod(0o600)
    swapped_tuntunctl.write_bytes(b"#!/bin/sh\nexit 66\n")
    swapped_tuntunctl.chmod(0o500)

    result = _run_candidate_authority_command_with_bootstrap_context(
        original,
        ("authority", "publish-installed"),
        candidate_context_path=candidate,
    )

    assert result.returncode == 70, result.stderr + result.stdout
    assert "trusted bootstrap unavailable" in result.stderr


def test_authority_publish_rejects_wrong_bootstrap_candidate_manifest_digest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(lifecycle_module, "owner_home", lambda: tmp_path)
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _real_authority_cli_candidate_bundle(tmp_path, monkeypatch)
    lifecycle_module._copy_bundle_directory(bundle, layout.release_path("0.1.0-beta.1"))
    candidate = layout.release_path("0.1.0-beta.1")

    result = _run_candidate_authority_command_with_bootstrap_context(
        candidate,
        ("authority", "publish-installed"),
        manifest_sha256="0" * 64,
    )

    assert result.returncode == 70, result.stderr + result.stdout
    assert "trusted bootstrap unavailable" in result.stderr


def test_deployment_cli_runtime_surfaces_bind_production_runtime_control(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tuntun_core.cli.commands import privacy as privacy_commands

    layout = ReleaseLayout.for_home(tmp_path)
    calls: list[tuple[str, object]] = []

    class FakeRuntimeControl:
        def __init__(self, actual_layout: ReleaseLayout) -> None:
            assert actual_layout == layout

        def activate_privacy_shield(self, reason: str) -> dict[str, object]:
            calls.append(("privacy", reason))
            return {"ok": True, "reason": reason}

        def disable_new_provider_attempts(self) -> dict[str, object]:
            calls.append(("providers:disable-new", True))
            return {"ok": True}

        def drain_provider_calls(self, timeout_seconds: int) -> dict[str, object]:
            calls.append(("providers:drain", timeout_seconds))
            return {"ok": True, "in_flight": 0}

        def verify_audit_compatibility(self) -> dict[str, object]:
            calls.append(("audit:verify", True))
            return {"ok": True, "count": 0, "reason": "ok"}

        def probe_service(self, probe_name: str) -> dict[str, object]:
            calls.append(("service:probe", probe_name))
            return {"ok": True, "probe": probe_name}

        def verify_protocol(self) -> dict[str, object]:
            calls.append(("service:verify-protocol", True))
            return {"ok": True, "protocol_version": "tuntun.core.phase1.service.v1"}

    for module in (privacy_commands, providers_commands, audit_commands, service_commands):
        monkeypatch.setattr(module, "layout", lambda: layout, raising=False)
        monkeypatch.setattr(module, "ProductionRuntimeControl", FakeRuntimeControl, raising=False)
    runner = CliRunner()

    cases = (
        (["privacy", "activate", "--reason", "packaging", "--json"], ("privacy", "packaging")),
        (["providers", "disable-new", "--json"], ("providers:disable-new", True)),
        (
            ["providers", "drain", "--timeout-seconds", "7", "--json"],
            ("providers:drain", 7),
        ),
        (["audit", "verify", "--json"], ("audit:verify", True)),
        (["service", "probe", "privacy", "--json"], ("service:probe", "privacy")),
        (["service", "verify-protocol", "--json"], ("service:verify-protocol", True)),
    )
    for argv, expected_call in cases:
        result = runner.invoke(app, argv)
        assert result.exit_code == 0, result.output
        assert calls[-1] == expected_call
        assert '"ok": true' in result.stdout


def test_production_runtime_control_uses_storage_audit_and_enforcement_settings(
    tmp_path: Path,
) -> None:
    from tuntun_core.deploy.runtime_control import ProductionRuntimeControl

    from tests.conftest import create_database, dispose_database

    layout = ReleaseLayout.for_home(tmp_path)
    layout.ensure_owner_only_roots()
    database = create_database(layout.database)
    try:
        control = ProductionRuntimeControl(
            layout,
            database_key=database.key,
            audit_key=b"K" * 32,
        )
        assert control.activate_privacy_shield("packaging")["ok"] is True
        assert control.disable_new_provider_attempts()["ok"] is True
        assert control.drain_provider_calls(timeout_seconds=1)["in_flight"] == 0
        assert control.verify_audit_compatibility()["reason"] == "ok"
        with database.engine.connect() as connection:
            keys = set(
                connection.exec_driver_sql(
                    "SELECT key FROM runtime_settings WHERE key IN "
                    "('privacy.shield.active','providers.lifecycle.disable_new') "
                    "OR key LIKE 'budget.cloud_egress_freeze.%'"
                ).scalars()
            )
        assert "privacy.shield.active" in keys
        assert "providers.lifecycle.disable_new" not in keys
        assert any(key.startswith("budget.cloud_egress_freeze.") for key in keys)
    finally:
        dispose_database(database)


@pytest.mark.parametrize("transport_phase", ["network_invocation_starting", "claim_begun"])
def test_production_runtime_control_refuses_to_drain_active_provider_call(
    tmp_path: Path,
    transport_phase: str,
) -> None:
    from tuntun_core.deploy.runtime_control import ProductionRuntimeControl

    from tests.conftest import create_database, dispose_database

    layout = ReleaseLayout.for_home(tmp_path)
    layout.ensure_owner_only_roots()
    database = create_database(layout.database)
    try:
        reservation_id = "00000000-0000-4000-8000-000000000001"
        request_id = "00000000-0000-4000-8000-000000000002"
        attempt_id = "00000000-0000-4000-8000-000000000003"
        authorization_id = "00000000-0000-4000-8000-000000000004"
        call_id = "00000000-0000-4000-8000-000000000005"
        with database.engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO budget_reservations "
                "(id,request_id,attempt_id,month_key,category,provider,model,outcome,"
                "reserved_micros_sgd,charged_micros_sgd,usage_ceiling_json,price_snapshot_json,"
                "primary_accounting_basis,missing_evidence_policy,pricing_version,"
                "price_source_sha256,fx_version,fx_source_sha256,pricing_commitment_key_id,"
                "pricing_commitment_hmac_b64,estimate_overrun,state,gateway_ordering_version,"
                "transport_phase,created_at,expires_at,settled_at,reconciled_at) "
                "VALUES(?,?,?,?,?,?,?,?,0,NULL,'{}',NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,"
                "NULL,0,'denied',1,'finished',?,?,NULL,NULL)",
                (
                    reservation_id,
                    request_id,
                    attempt_id,
                    "2026-09",
                    "llm",
                    "openai",
                    "gpt-5.6-sol",
                    "deny_unknown_price",
                    "2026-09-01T00:00:00.000000Z",
                    "2026-09-01T00:15:00.000000Z",
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO provider_calls "
                "(id,request_id,attempt_id,authorization_id,budget_reservation_id,purpose,"
                "provider,model,request_hmac_key_id,request_hmac_b64,response_hmac_key_id,"
                "response_hmac_b64,category,outcome,gateway_ordering_version,transport_phase,"
                "provider_usage_json,provider_usage_receipt_key_id,"
                "provider_usage_receipt_hmac_b64,started_at,finished_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,NULL,NULL,?,?,1,?,NULL,NULL,NULL,?,NULL)",
                (
                    call_id,
                    request_id,
                    attempt_id,
                    authorization_id,
                    reservation_id,
                    "cloud_reasoning",
                    "openai",
                    "gpt-5.6-sol",
                    "provider-request-v1",
                    "A" * 43 + "=",
                    "llm",
                    "started",
                    transport_phase,
                    "2026-09-01T00:00:01.000000Z",
                ),
            )
        control = ProductionRuntimeControl(layout, database_key=database.key)

        with pytest.raises(InstallationError, match="provider drain incomplete"):
            control.drain_provider_calls(timeout_seconds=1)
    finally:
        dispose_database(database)


def test_service_entrypoint_delegates_to_production_runtime_after_config_validation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config = tmp_path / "core.yaml"
    config.write_text("{}\n", encoding="utf-8")
    config.chmod(0o600)
    called: dict[str, Path] = {}

    def run_runtime(actual_config: Path) -> int:
        called["config"] = actual_config
        return 0

    monkeypatch.setattr(lifecycle_module, "run_production_service_runtime", run_runtime)

    assert lifecycle_module.service_main(["--config", str(config)]) == 0
    assert called == {"config": config}


def test_upgrade_drains_providers_backs_up_before_switch_and_rolls_back_on_readiness_failure(
    tmp_path: Path,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    ops = FakeOps(readiness_ok=False)

    with pytest.raises(InstallationError, match="candidate readiness unavailable"):
        UpgradeCoordinator(layout, ops).apply(tmp_path / "candidate.tar.zst", "0.1.0-beta.1")

    assert layout.current.resolve() == prior
    assert ops.events == [
        "preflight",
        "privacy:activate",
        "providers:disable-new",
        "providers:drain-zero",
        "backup:create",
        "backup:verify",
        "bundle:verify",
        "candidate:storage:compatibility",
        "candidate:audit:compatibility",
        "candidate:model:compatibility",
        "candidate:migration:graph",
        "candidate:protocol:compatibility",
        "service:stop",
        "link:switch",
        "storage:migrate",
        "database:head:verify",
        "service:start",
        "candidate:privacy_probe",
        "candidate:listener_probe",
        "candidate:storage_probe",
        "candidate:network_probe",
        "candidate:device_probe",
        "readiness:check",
        "service:stop",
        "link:restore",
        "backup:restore",
        "storage:verify",
        "storage:verify",
        "service:start",
        "storage:verify",
        "protocol:verify",
        "storage:verify",
    ]


def test_repair_same_version_failure_preserves_active_release_and_current_link(
    tmp_path: Path,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    active = _release(layout, "0.1.0-beta.1")
    marker = active / "active-runtime-marker"
    marker.write_text("must survive repair rollback\n", encoding="utf-8")
    marker.chmod(0o400)
    layout.publish_current(active)
    bundle = _candidate_bundle(tmp_path)
    ops = FakeOps(readiness_ok=False)

    with pytest.raises(InstallationError, match="candidate readiness unavailable"):
        UpgradeCoordinator(layout, ops).repair(bundle, "0.1.0-beta.1")

    assert marker.read_text(encoding="utf-8") == "must survive repair rollback\n"
    assert layout.current.is_symlink()
    assert layout.current.resolve(strict=True) == active


def test_upgrade_recovery_attempts_all_inverses_when_recovery_stop_fails(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    ops = FakeOps(readiness_ok=False, fail_recovery_stop=True)

    with pytest.raises(InstallationError, match="candidate readiness unavailable"):
        UpgradeCoordinator(layout, ops).apply(tmp_path / "candidate.tar.zst", "0.1.0-beta.1")

    record = LifecycleJournal(layout).latest()
    assert record is not None
    assert record.state == "needs_owner_recovery"
    assert layout.current.resolve() == prior
    assert ops.events[-9:] == [
        "service:stop",
        "link:restore",
        "backup:restore",
        "storage:verify",
        "storage:verify",
        "service:start",
        "storage:verify",
        "protocol:verify",
        "storage:verify",
    ]
    attempted_recovery = [
        item for item in record.recovery if item.get("state", "attempted") != "planned"
    ]
    assert [item["name"] for item in attempted_recovery] == [
        "ownership:close",
        "service:stop",
        "link:restore",
        "database:restore",
        "storage:verify",
        "candidate:remove",
        "staging:remove",
        "service:start",
        "protocol:verify",
    ]
    assert attempted_recovery[0]["ok"] is True
    assert attempted_recovery[1]["ok"] is False
    assert attempted_recovery[2]["ok"] is True
    assert attempted_recovery[3]["ok"] is True
    assert record.primary_error == "candidate readiness unavailable"

    ops.fail_recovery_stop = False
    RecoveryCoordinator(layout, ops).resume(record.record_id)
    resumed = LifecycleJournal(layout).load(record.record_id)
    assert resumed.state == "recovered"
    assert layout.current.resolve() == prior
    assert resumed.primary_error == "candidate readiness unavailable"


def test_repeated_recovery_resume_does_not_restore_a_verified_backup_twice(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    candidate = _release(layout, "0.1.0-beta.1")
    layout.publish_current(candidate)
    bundle = tmp_path / "candidate"
    bundle.mkdir()
    backup = layout.backups / "0.1.0-beta.1.pre-upgrade.tuntunbak"
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_text("encrypted-backup\n", encoding="utf-8")
    backup.chmod(0o600)
    journal = LifecycleJournal(layout)
    record = journal.begin(
        mode="upgrade",
        bundle=bundle,
        version="0.1.0-beta.1",
        previous_current=prior,
    )
    record.backup = str(backup)
    record.candidate = str(candidate)
    journal.mark_step(record, "backup:verify", "completed", None)
    journal.finish(record, "needs_owner_recovery", primary_error="candidate readiness unavailable")
    ops = FakeOps()
    ops.backup_path = backup

    RecoveryCoordinator(layout, ops).resume(record.record_id)
    RecoveryCoordinator(layout, ops).resume(record.record_id)

    assert ops.events.count("backup:restore") == 1
    assert LifecycleJournal(layout).load(record.record_id).state == "recovered"


def test_recovery_resume_ignores_stale_backup_without_verified_step(tmp_path: Path) -> None:
    class StaleBackupOps(FakeOps):
        def restore_encrypted_backup(self, backup: Path) -> None:
            self.events.append(f"unexpected-restore:{backup}")
            raise AssertionError("stale backup must not be restored")

    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    candidate = _release(layout, "0.1.0-beta.1")
    layout.publish_current(candidate)
    bundle = tmp_path / "candidate"
    bundle.mkdir()
    backup = layout.backups / "0.1.0-beta.1.stale.tuntunbak"
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_text("stale-backup\n", encoding="utf-8")
    backup.chmod(0o600)
    journal = LifecycleJournal(layout)
    record = journal.begin(
        mode="upgrade",
        bundle=bundle,
        version="0.1.0-beta.1",
        previous_current=prior,
    )
    record.backup = str(backup)
    record.candidate = str(candidate)
    journal.finish(record, "needs_owner_recovery", primary_error="candidate readiness unavailable")
    ops = StaleBackupOps()

    RecoveryCoordinator(layout, ops).resume(record.record_id)

    assert all(not event.startswith("unexpected-restore") for event in ops.events)
    assert LifecycleJournal(layout).load(record.record_id).state == "recovered"


def test_recovery_resume_continues_after_completed_recovery_phase(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    candidate = _release(layout, "0.1.0-beta.1")
    layout.publish_current(prior)
    bundle = tmp_path / "candidate"
    bundle.mkdir()
    backup = layout.backups / "0.1.0-beta.1.verified.tuntunbak"
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_text("encrypted-backup\n", encoding="utf-8")
    backup.chmod(0o600)
    journal = LifecycleJournal(layout)
    record = journal.begin(
        mode="upgrade",
        bundle=bundle,
        version="0.1.0-beta.1",
        previous_current=prior,
    )
    record.backup = str(backup)
    record.candidate = str(candidate)
    journal.mark_step(record, "backup:verify", "completed", None)
    journal.mark_recovery(record, "service:stop", ok=True, error=None)
    journal.mark_recovery(record, "link:restore", ok=True, error=None)
    journal.finish(record, "needs_owner_recovery", primary_error="candidate readiness unavailable")
    ops = FakeOps()
    ops.backup_path = backup

    RecoveryCoordinator(layout, ops).resume(record.record_id)

    assert ops.events == [
        "backup:restore",
        "storage:verify",
        "storage:verify",
        "service:start",
        "storage:verify",
        "protocol:verify",
        "storage:verify",
    ]
    assert LifecycleJournal(layout).load(record.record_id).state == "recovered"


def test_unverified_or_partial_backup_is_not_eligible_for_recovery(tmp_path: Path) -> None:
    class PartialBackupOps(FakeOps):
        def create_encrypted_backup(self, destination: Path) -> Path:
            self.events.append("backup:create")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text("partial\n", encoding="utf-8")
            self.backup_path = destination
            raise RuntimeError("disk full")

        def restore_encrypted_backup(self, backup: Path) -> None:
            self.events.append(f"unexpected-restore:{backup}")
            raise AssertionError("unverified backup must not be restored")

    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    ops = PartialBackupOps()

    with pytest.raises(InstallationError, match="upgrade failed closed"):
        UpgradeCoordinator(layout, ops).apply(tmp_path / "candidate.tar.zst", "0.1.0-beta.1")

    record = LifecycleJournal(layout).latest()
    assert record is not None
    assert record.backup is None
    assert record.state == "recovered"
    assert all(not event.startswith("unexpected-restore") for event in ops.events)


def test_upgrade_backup_paths_are_unique_per_lifecycle_record(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    ops = FakeOps(readiness_ok=False)

    for index in range(2):
        bundle = tmp_path / f"candidate-{index}.tar.zst"
        with pytest.raises(InstallationError, match="candidate readiness unavailable"):
            UpgradeCoordinator(layout, ops).apply(bundle, "0.1.0-beta.1")

    records = sorted(layout.journal.glob("*.json"))
    upgrade_records = [
        LifecycleJournal(layout).load(UUID(path.stem))
        for path in records
        if LifecycleJournal(layout).load(UUID(path.stem)).mode == "upgrade"
    ]
    backups = {record.backup for record in upgrade_records}
    assert len(backups) == 2
    for record in upgrade_records:
        assert record.backup is not None
        assert str(record.record_id) in Path(record.backup).name


def test_recovery_coordinator_resume_replays_durable_upgrade_inverses(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    candidate = _release(layout, "0.1.0-beta.1")
    layout.publish_current(candidate)
    bundle = tmp_path / "candidate"
    bundle.mkdir()
    backup = layout.backups / "0.1.0-beta.1.pre-upgrade.tuntunbak"
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_text("encrypted-backup\n", encoding="utf-8")
    backup.chmod(0o600)
    journal = LifecycleJournal(layout)
    record = journal.begin(
        mode="upgrade",
        bundle=bundle,
        version="0.1.0-beta.1",
        previous_current=prior,
    )
    record.backup = str(backup)
    record.candidate = str(candidate)
    journal.mark_step(record, "backup:verify", "completed", None)
    journal.finish(record, "needs_owner_recovery", primary_error="candidate readiness unavailable")
    ops = FakeOps()
    ops.backup_path = backup

    RecoveryCoordinator(layout, ops).resume(record.record_id)

    recovered = LifecycleJournal(layout).load(record.record_id)
    assert recovered.state == "recovered"
    assert layout.current.resolve() == prior
    assert not candidate.exists()
    assert ops.events == [
        "service:stop",
        "link:restore",
        "backup:restore",
        "storage:verify",
        "storage:verify",
        "service:start",
        "storage:verify",
        "protocol:verify",
        "storage:verify",
    ]


def test_recovery_rejects_tampered_journal_paths_before_any_effect(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    candidate = _release(layout, "0.1.0-beta.1")
    layout.publish_current(candidate)
    bundle = tmp_path / "candidate"
    bundle.mkdir()
    journal = LifecycleJournal(layout)
    record = journal.begin(
        mode="upgrade",
        bundle=bundle,
        version="0.1.0-beta.1",
        previous_current=prior,
    )
    record.backup = str(tmp_path / "outside.tuntunbak")
    record.candidate = str(candidate)
    journal.mark_step(record, "backup:verify", "completed", None)
    journal.finish(record, "needs_owner_recovery", primary_error="candidate readiness unavailable")
    ops = FakeOps()

    with pytest.raises(InstallationError, match="lifecycle record invalid"):
        RecoveryCoordinator(layout, ops).resume(record.record_id)

    assert ops.events == []


def test_recovery_rejects_malformed_record_state_before_any_effect(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    layout.ensure_owner_only_roots()
    record_path = layout.journal / "00000000-0000-4000-8000-000000000000.json"
    record_path.write_text(
        (
            '{"backup":null,"bootstrap_authority_kind":null,"bootstrap_nonce":null,'
            '"bundle_sha256":"' + "0" * 64 + '","candidate":null,"candidate_sha256":null,'
            '"mode":"upgrade","preflight_result_sha256":null,"previous_current":null,'
            '"primary_error":"boom","record_id":"00000000-0000-4000-8000-000000000000",'
            '"recovery":[],"source_policy_sha256":null,"state":"armed","steps":[],'
            '"target_id":null,"version":"0.1.0-beta.1"}\n'
        ),
        encoding="utf-8",
    )
    record_path.chmod(0o600)
    ops = FakeOps()

    with pytest.raises(InstallationError, match="lifecycle record invalid"):
        RecoveryCoordinator(layout, ops).resume(UUID("00000000-0000-4000-8000-000000000000"))

    assert ops.events == []


def test_readiness_rejects_public_listener_and_reports_reachy_hardware_unavailable() -> None:
    report = ReadinessChecker(
        allowed_private_lan_ip="192.168.50.10",
        require_reachy=True,
    ).evaluate(
        listeners=[
            "Python TCP 127.0.0.1:8787 (LISTEN)",
            "Python TCP 192.168.50.10:7443 (LISTEN)",
            "Python TCP 0.0.0.0:7443 (LISTEN)",
        ],
        reachy_available=None,
    )

    assert not report.ok
    assert report.failures == (
        "public_listener:0.0.0.0:7443",
        "reachy_hardware_unavailable",
    )


def test_readiness_requires_rfc1918_lan_address_not_link_local() -> None:
    with pytest.raises(ValueError, match="allowed LAN listener must be RFC1918"):
        ReadinessChecker(allowed_private_lan_ip="169.254.10.4").evaluate(
            listeners=[],
            reachy_available=False,
        )


def test_readiness_rejects_empty_listener_output() -> None:
    report = ReadinessChecker(allowed_private_lan_ip="192.168.50.10").evaluate(
        listeners=[],
        reachy_available=False,
    )

    assert report.failures == (
        "missing_listener:127.0.0.1:8787",
        "missing_listener:192.168.50.10:7443",
    )


@pytest.mark.parametrize(
    "line,reason",
    [
        ("garbled listener line", "unparsed_listener:line"),
        ("Python TCP [::1]:8787 (LISTEN)", "unexpected_listener:[::1]:8787"),
        ("Python TCP [2001:db8::10]:7443 (LISTEN)", "public_listener:[2001:db8::10]:7443"),
        ("Python TCP 192.168.50.10:8444 (LISTEN)", "unexpected_listener:192.168.50.10:8444"),
        ("Python TCP 127.0.0.1:8443 (LISTEN)", "unexpected_listener:127.0.0.1:8443"),
    ],
)
def test_readiness_rejects_unparsed_ipv6_and_unexpected_listeners(
    line: str,
    reason: str,
) -> None:
    report = ReadinessChecker(allowed_private_lan_ip="192.168.50.10").evaluate(
        listeners=[
            "Python TCP 127.0.0.1:8787 (LISTEN)",
            "Python TCP 192.168.50.10:7443 (LISTEN)",
            line,
        ],
        reachy_available=True,
    )

    assert reason in report.failures


def test_production_readiness_rejects_exit_zero_with_public_listener(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    release = _release(layout, "0.1.0-beta.1")
    bin_dir = release / "bin"
    bin_dir.mkdir(exist_ok=True)
    service = bin_dir / "tuntun-core-service"
    service.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    service.chmod(0o500)
    layout.publish_current(release)
    ops = ProductionLifecycleOps(layout)

    monkeypatch.setattr(ops, "_launchd_pid", lambda: 4242, raising=False)
    monkeypatch.setattr(ops, "_process_executable", lambda _pid: service, raising=False)
    monkeypatch.setattr(
        ops,
        "_listener_inventory",
        lambda _pid: (
            "Python TCP 127.0.0.1:8787 (LISTEN)",
            "Python TCP 192.168.50.10:7443 (LISTEN)",
            "Python TCP 0.0.0.0:7443 (LISTEN)",
        ),
        raising=False,
    )
    monkeypatch.setattr(ops, "_probe_status", lambda _probe: True, raising=False)
    monkeypatch.setattr(ops, "_reachy_available", lambda: None, raising=False)
    monkeypatch.setattr(
        ops,
        "_run_tuntunctl_allowing_failure",
        lambda *args: subprocess.CompletedProcess(args, 0, "{}", ""),
    )

    assert ops.check_readiness() is False


def test_production_readiness_rejects_wrong_launchd_executable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    release = _release(layout, "0.1.0-beta.1")
    bin_dir = release / "bin"
    bin_dir.mkdir(exist_ok=True)
    service = bin_dir / "tuntun-core-service"
    service.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    service.chmod(0o500)
    wrong = tmp_path / "wrong-service"
    wrong.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    wrong.chmod(0o500)
    layout.publish_current(release)
    ops = ProductionLifecycleOps(layout)

    monkeypatch.setattr(ops, "_launchd_pid", lambda: 4242, raising=False)
    monkeypatch.setattr(ops, "_process_executable", lambda _pid: wrong, raising=False)

    assert ops.check_readiness() is False


def test_production_readiness_rejects_missing_reachy_hardware(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    release = _release(layout, "0.1.0-beta.1")
    bin_dir = release / "bin"
    bin_dir.mkdir(exist_ok=True)
    service = bin_dir / "tuntun-core-service"
    service.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    service.chmod(0o500)
    layout.publish_current(release)
    ops = ProductionLifecycleOps(layout)

    monkeypatch.setattr(ops, "_launchd_pid", lambda: 4242, raising=False)
    monkeypatch.setattr(ops, "_process_executable", lambda _pid: service, raising=False)
    monkeypatch.setattr(
        ops,
        "_listener_inventory",
        lambda _pid: (
            "Python TCP 127.0.0.1:8787 (LISTEN)",
            "Python TCP 192.168.50.10:7443 (LISTEN)",
        ),
        raising=False,
    )
    monkeypatch.setattr(ops, "_probe_status", lambda _probe: True, raising=False)
    monkeypatch.setattr(ops, "_reachy_available", lambda: None, raising=False)

    assert ops.check_readiness() is False


def test_launchctl_bootout_absent_and_bootstrap_loaded_are_idempotent(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    commands: list[tuple[str, ...]] = []

    def run(
        argv: Sequence[str],
        *,
        check: bool,
        capture_output: bool,
        text: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[str]:
        del check, capture_output, text, timeout
        command = tuple(argv)
        commands.append(command)
        if command[:3] == ("/bin/launchctl", "print", f"gui/{os.getuid()}/com.tuntun.core"):
            return subprocess.CompletedProcess(command, 3, "", "not found")
        if command[:2] == ("/bin/launchctl", "bootout"):
            return subprocess.CompletedProcess(command, 3, "", "not found")
        if command[:2] == ("/bin/launchctl", "bootstrap"):
            return subprocess.CompletedProcess(command, 3, "", "already loaded")
        raise AssertionError(command)

    monkeypatch.setattr(subprocess, "run", run)
    ops = ProductionLifecycleOps(layout)

    ops.stop_service()
    commands.clear()

    def run_loaded(argv: Sequence[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        del kwargs
        command = tuple(argv)
        commands.append(command)
        if command[:3] == ("/bin/launchctl", "print", f"gui/{os.getuid()}/com.tuntun.core"):
            return subprocess.CompletedProcess(command, 0, "pid = 4242\n", "")
        if command[:2] == ("/bin/launchctl", "bootstrap"):
            return subprocess.CompletedProcess(command, 5, "", "already loaded")
        raise AssertionError(command)

    monkeypatch.setattr(subprocess, "run", run_loaded)
    ops.start_service()

    assert commands == [("/bin/launchctl", "print", f"gui/{os.getuid()}/com.tuntun.core")]


@pytest.mark.parametrize("command", ["bootout", "bootstrap"])
def test_launchctl_errors_when_postcondition_is_not_met(
    command: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    calls: list[tuple[str, ...]] = []

    def run(argv: Sequence[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        del kwargs
        actual = tuple(argv)
        calls.append(actual)
        if actual[:3] == ("/bin/launchctl", "print", f"gui/{os.getuid()}/com.tuntun.core"):
            if command == "bootout":
                return subprocess.CompletedProcess(actual, 0, "pid = 4242\n", "")
            return subprocess.CompletedProcess(actual, 3, "", "not found")
        if actual[:2] == ("/bin/launchctl", command):
            return subprocess.CompletedProcess(actual, 0, "", "")
        raise AssertionError(actual)

    monkeypatch.setattr(subprocess, "run", run)
    ops = ProductionLifecycleOps(layout)

    with pytest.raises(InstallationError, match="launchd operation failed"):
        if command == "bootout":
            ops.stop_service()
        else:
            ops.start_service()

    assert calls[1][:2] == ("/bin/launchctl", command)


def test_verified_runtime_command_uses_descriptor_and_sanitized_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    executable = tmp_path / "tool"
    executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    executable.chmod(0o500)
    fd = os.open(executable, os.O_RDONLY)
    captured: dict[str, object] = {}

    def run(argv: Sequence[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        captured["argv"] = tuple(argv)
        captured["env"] = kwargs.get("env")
        captured["pass_fds"] = kwargs.get("pass_fds")
        return subprocess.CompletedProcess(tuple(argv), 0, "", "")

    monkeypatch.setenv("PYTHONPATH", "ambient")
    monkeypatch.setenv("TUNTUN_DATABASE_KEY", "secret")
    monkeypatch.setattr(subprocess, "run", run)

    _run_verified_runtime_command(fd, ("--version",))

    assert captured["argv"] == ("/bin/sh", f"/dev/fd/{fd}", "--version")
    assert captured["pass_fds"] == (fd,)
    assert captured["env"] == {
        "HOME": str(Path.home()),
        "LANG": "C.UTF-8",
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
    }


def test_clean_install_rejects_existing_runtime_without_mutation(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    ops = FakeOps()

    with pytest.raises(InstallationError, match="existing runtime detected; use upgrade"):
        Installer(layout, ops).install(tmp_path / "candidate.tar.zst", "0.1.0-beta.1")

    assert layout.current.resolve() == prior
    assert ops.events == []


def test_public_clean_install_cannot_synthesize_bootstrap_authority(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _candidate_bundle(tmp_path)
    ops = FakeOps()

    with pytest.raises(InstallationError, match="native bootstrap unavailable"):
        Installer(layout, ops).install(bundle, "0.1.0-beta.1")

    assert not layout.root.exists()
    assert ops.events == []


def test_verified_bootstrap_preflight_is_not_publicly_constructible(tmp_path: Path) -> None:
    bundle = _candidate_bundle(tmp_path)
    digest = BootstrapSeal.digest_bundle(bundle)

    with pytest.raises(TypeError, match="native-created only"):
        VerifiedBootstrapPreflight(
            report=PreflightReport(ok=True),
            approval=BootstrapApproval(
                nonce="nonce:synthetic",
                target_id="target:opaque-01",
                candidate_sha256=digest,
                source_policy_sha256="a" * 64,
            ),
            seal=BootstrapSeal(
                candidate_sha256=digest,
                version="0.1.0-beta.1",
                nonce="nonce:synthetic",
            ),
        )


def test_install_verified_consumes_one_use_bootstrap_and_rejects_replay(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    bundle = tmp_path / "candidate"
    bundle.mkdir()
    (bundle / "manifest.json").write_text('{"version":"0.1.0-beta.1"}\n', encoding="utf-8")
    ops = FakeOps()
    preflight = _verified_preflight(bundle)

    installed = Installer(layout, ops).install_verified(bundle, "0.1.0-beta.1", preflight)

    assert layout.current.resolve() == installed
    assert "bootstrap_nonce:claim" in ops.events
    assert "bootstrap_result:consume" in ops.events
    record = LifecycleJournal(layout).latest()
    assert record is not None
    assert record.bootstrap_authority_kind == "one_use_bootstrap"
    assert record.bootstrap_nonce == "nonce:synthetic"
    assert record.target_id == "target:opaque-01"
    assert record.candidate_sha256 == preflight.approval.candidate_sha256
    assert record.source_policy_sha256 == "a" * 64
    assert record.preflight_result_sha256 is not None
    assert len(record.preflight_result_sha256) == 64
    with pytest.raises(InstallationError, match="trusted bootstrap unavailable"):
        Installer(layout, ops).install_verified(bundle, "0.1.0-beta.1", preflight)


def test_install_rechecks_staged_candidate_commitment_immediately_before_current_switch(
    tmp_path: Path,
) -> None:
    class TamperingOps(FakeOps):
        def install_launch_agent(self, path: Path) -> None:
            self.events.append("launch_agent:install")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("plist\n", encoding="utf-8")
            installed_manifest = self.installed_candidate / "manifest.json"
            installed_manifest.unlink()
            installed_manifest.write_text(
                '{"version":"0.1.0-beta.1","tampered":true}\n',
                encoding="utf-8",
            )
            installed_manifest.chmod(0o400)

        @property
        def installed_candidate(self) -> Path:
            return layout.release_path("0.1.0-beta.1")

    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _candidate_bundle(tmp_path)
    ops = TamperingOps()
    preflight = _verified_preflight(bundle)

    with pytest.raises(InstallationError, match="trusted bootstrap unavailable"):
        Installer(layout, ops).install_verified(bundle, "0.1.0-beta.1", preflight)

    assert not os.path.lexists(layout.current)
    assert "bootstrap_result:consume" in ops.events


def test_install_consumes_bootstrap_seal_before_managed_mutations_blocking_reuse(
    tmp_path: Path,
) -> None:
    class SwappingBundleOps(FakeOps):
        def verify_candidate_bundle(self, bundle: Path, version: str, release: Path) -> None:
            super().verify_candidate_bundle(bundle, version, release)
            (bundle / "manifest.json").write_text(
                '{"version":"0.1.0-beta.1","swapped":true}\n',
                encoding="utf-8",
            )

    layout = ReleaseLayout.for_home(tmp_path)
    bundle = _candidate_bundle(tmp_path)
    ops = SwappingBundleOps()
    preflight = _verified_preflight(bundle)

    installed = Installer(layout, ops).install_verified(bundle, "0.1.0-beta.1", preflight)

    assert layout.current.resolve(strict=True) == installed
    assert "bootstrap_result:consume" in ops.events
    with pytest.raises(InstallationError, match="trusted bootstrap unavailable"):
        Installer(layout, ops).install_verified(bundle, "0.1.0-beta.1", preflight)


def test_bootstrap_digest_rejects_hardlinked_candidate_file(tmp_path: Path) -> None:
    bundle = tmp_path / "candidate"
    bundle.mkdir()
    payload = bundle / "manifest.json"
    payload.write_text('{"version":"0.1.0-beta.1"}\n', encoding="utf-8")
    os.link(payload, bundle / "manifest.copy.json")

    with pytest.raises(PathSecurityError, match="single-link regular file"):
        BootstrapSeal.digest_bundle(bundle)


def test_managed_roots_reject_preexisting_symlink(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()
    layout.root.parent.mkdir(parents=True)
    layout.root.symlink_to(outside, target_is_directory=True)

    with pytest.raises(PathSecurityError, match="managed path is a symlink"):
        layout.ensure_owner_only_roots()


def test_current_link_publish_rejects_release_replacement_race(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    release = _release(layout, "0.1.0-beta.1")
    outside = tmp_path / "outside"
    outside.mkdir()
    real_replace = os.replace

    def replace_after_target_swap(source: Path | str, destination: Path | str) -> None:
        shutil.rmtree(release)
        release.symlink_to(outside, target_is_directory=True)
        real_replace(source, destination)

    monkeypatch.setattr(os, "replace", replace_after_target_swap)

    with pytest.raises(PathSecurityError, match="managed path changed during operation"):
        layout.publish_current(release)

    assert not os.path.lexists(layout.current)


def test_current_link_publish_restores_prior_link_when_new_target_races(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    candidate = _release(layout, "0.1.0-beta.1")
    outside = tmp_path / "outside"
    outside.mkdir()
    layout.publish_current(prior)
    real_replace = os.replace

    def replace_after_target_swap(source: Path | str, destination: Path | str) -> None:
        shutil.rmtree(candidate)
        candidate.symlink_to(outside, target_is_directory=True)
        real_replace(source, destination)

    monkeypatch.setattr(os, "replace", replace_after_target_swap)

    with pytest.raises(PathSecurityError, match="managed path changed during operation"):
        layout.publish_current(candidate)

    assert layout.current.resolve() == prior


def test_uninstall_preserves_state_models_backups_and_keychain_marker(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    release = _release(layout, "0.1.0-beta.1")
    layout.publish_current(release)
    layout.ensure_owner_only_roots()
    (layout.data / "household.db").write_text("encrypted-db\n", encoding="utf-8")
    (layout.models / "manifest.yaml").write_text("models: []\n", encoding="utf-8")
    (layout.backups / "pre-upgrade.tuntunbak").write_text("encrypted-backup\n", encoding="utf-8")
    ops = FakeOps()

    preserved = Installer(layout, ops).uninstall_preserving_state()

    assert not layout.current.exists()
    assert not release.exists()
    assert (layout.data / "household.db").exists()
    assert (layout.models / "manifest.yaml").exists()
    assert (layout.backups / "pre-upgrade.tuntunbak").exists()
    assert preserved == (layout.data, layout.models, layout.backups)
    assert ops.events == ["service:stop", "launch_agent:remove"]


def test_launchd_renderer_uses_actual_home_and_service_executable(tmp_path: Path) -> None:
    layout = ReleaseLayout.for_home(tmp_path)
    plist = render_launchd_plist(layout)

    assert plist["ProgramArguments"] == [
        str(layout.current / "bin/tuntun-core-service"),
        "--config",
        str(layout.root / "config/core.yaml"),
    ]
    assert plist["WorkingDirectory"] == str(layout.current)
    assert plist["StandardOutPath"] == str(layout.logs / "core.out.log")
    assert plist["StandardErrorPath"] == str(layout.logs / "core.err.log")
    assert "EnvironmentVariables" not in plist


def test_launchd_plist_and_shell_wrappers_do_not_expose_bypass_or_public_listener() -> None:
    root = Path(__file__).resolve().parents[3]
    with (root / "deploy/macos/com.tuntun.core.plist").open("rb") as handle:
        plist = plistlib.load(handle)

    assert plist["Label"] == "com.tuntun.core"
    assert plist["KeepAlive"] is True
    assert plist["SoftResourceLimits"]["Core"] == 0
    assert "EnvironmentVariables" not in plist

    forbidden = {
        "--skip-preflight",
        "--skip-init",
        "--stage-only",
        "--no-activate",
        "0.0.0.0",
        "ngrok",
        "port-forward",
        "python3",
        "exec tuntunctl",
        "/Users/owner",
    }
    for script in ("install.sh", "upgrade.sh", "rollback.sh", "uninstall.sh"):
        path = root / "deploy/macos" / script
        source = path.read_text(encoding="utf-8")
        assert os.access(path, os.X_OK)
        assert all(item not in source for item in forbidden)


def test_install_shell_delegates_descriptor_handoff_to_packaged_launcher() -> None:
    root = Path(__file__).resolve().parents[3]
    source = (root / "deploy/macos/install.sh").read_text(encoding="utf-8")

    assert "tuntun-verified-launcher" in source
    assert '--program "$BOOTSTRAP"' in source
    assert 'exec 9< "$BOOTSTRAP"' not in source
    assert "/dev/fd/${BOOTSTRAP_FD}" not in source
    assert 'exec "$BOOTSTRAP" clean-install' not in source


def test_installed_update_and_service_commands_bind_real_lifecycle_operations(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(update_commands, "owner_home", lambda: tmp_path, raising=False)
    monkeypatch.setattr(service_commands, "owner_home", lambda: tmp_path, raising=False)
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    ops = FakeOps()
    service_calls: list[Path] = []

    monkeypatch.setattr(
        update_commands, "ProductionLifecycleOps", lambda actual: ops, raising=False
    )
    monkeypatch.setattr(
        service_commands,
        "run_installed_service",
        lambda actual: service_calls.append(actual.home),
        raising=False,
    )
    runner = CliRunner()

    update = runner.invoke(app, ["update", "apply", "--candidate", str(candidate)])
    service = runner.invoke(app, ["service", "run"])

    assert update.exit_code == 0
    assert update.stdout == "0.1.0-beta.1\n"
    assert update.stderr == ""
    assert "privacy:activate" in ops.events
    assert service.exit_code == 0
    assert service_calls == [tmp_path]


def test_update_repair_and_recovery_commands_bind_lifecycle_operations(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(update_commands, "owner_home", lambda: tmp_path, raising=False)
    layout = ReleaseLayout.for_home(tmp_path)
    prior = _release(layout, "0.1.0-alpha.1")
    layout.publish_current(prior)
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    ops = FakeOps()
    monkeypatch.setattr(
        update_commands, "ProductionLifecycleOps", lambda actual: ops, raising=False
    )
    journal = LifecycleJournal(layout)
    record = journal.begin(
        mode="upgrade",
        bundle=candidate,
        version="0.1.0-beta.1",
        previous_current=prior,
    )
    journal.finish(record, "needs_owner_recovery", primary_error="candidate readiness unavailable")
    runner = CliRunner()

    repair = runner.invoke(app, ["update", "repair", "--candidate", str(candidate)])
    recovery = runner.invoke(
        app, ["update", "resume-recovery", "--record-id", str(record.record_id)]
    )

    assert repair.exit_code == 0
    assert repair.stdout == "0.1.0-beta.1\n"
    assert recovery.exit_code == 0
    assert ops.events[-4:] == ["service:stop", "link:restore", "service:start", "protocol:verify"]


def test_clean_install_module_entrypoint_calls_production_clean_install(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    called: dict[str, Path] = {}

    def clean_install(**kwargs: Path) -> Path:
        called.update(kwargs)
        return tmp_path / "installed"

    monkeypatch.setattr(lifecycle_cli, "production_clean_install", clean_install)
    code = lifecycle_cli.main(
        [
            "clean-install",
            "--candidate",
            str(candidate),
            "--bootstrap-authorization",
            str(tmp_path / "authorization.json"),
            "--owner-trust",
            str(tmp_path / "owner-trust.json"),
            "--owner-presence-receipt",
            str(tmp_path / "presence.json"),
            "--home",
            str(tmp_path),
        ]
    )

    assert code == 0
    assert called["candidate_dir"] == candidate
    assert called["home"] == tmp_path


def test_clean_install_module_entrypoint_fails_closed_without_native_bootstrap(
    tmp_path: Path,
) -> None:
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "tuntun_core.deploy.lifecycle_cli",
            "clean-install",
            "--candidate",
            str(candidate),
            "--bootstrap-authorization",
            str(tmp_path / "authorization.json"),
            "--owner-trust",
            str(tmp_path / "owner-trust.json"),
            "--owner-presence-receipt",
            str(tmp_path / "presence.json"),
            "--home",
            str(tmp_path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 70
    assert completed.stdout == ""
    assert completed.stderr == "native bootstrap unavailable\n"
