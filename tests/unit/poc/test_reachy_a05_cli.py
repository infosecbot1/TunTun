from __future__ import annotations

import hashlib
import json
import zipfile
from io import BytesIO
from pathlib import Path

import pytest
import tuntun_core.cli.commands.reachy as reachy_commands
from tuntun_contracts.base import JCS_MAX_SAFE_INTEGER
from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
from tuntun_core.adapters.reachy.deploy_a05 import (
    ReachyA05BundleDescriptor,
    ReachyA05DeploymentError,
    ReachyA05DeploymentResult,
)
from tuntun_core.adapters.reachy.production_a05 import (
    ReachyA05DecommissionResult,
    ReachyA05PhysicalRuntime,
)
from tuntun_core.cli.main import app
from typer.testing import CliRunner

from scripts.build_reachy_a05_bundle import build_reachy_a05_bundle
from tests.fixtures.reachy_a05_commissioning import private_repository


def _wheel_bytes(distribution: str) -> bytes:
    output = BytesIO()
    wheel_metadata = (
        b"Wheel-Version: 1.0\nGenerator: tuntun-test\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
    )
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(f"{distribution}-0.1.0.dev0.dist-info/WHEEL", wheel_metadata)
        archive.writestr(f"{distribution}/__init__.py", b"")
    return output.getvalue()


def _write_project_wheels(tmp_path: Path) -> tuple[Path, Path]:
    contracts = tmp_path / "tuntun_contracts-0.1.0.dev0-py3-none-any.whl"
    edge = tmp_path / "tuntun_edge-0.1.0.dev0-py3-none-any.whl"
    contracts.write_bytes(_wheel_bytes("tuntun_contracts"))
    edge.write_bytes(_wheel_bytes("tuntun_edge"))
    return contracts, edge


def _write_bundle(tmp_path: Path) -> tuple[Path, str]:
    contracts, edge = _write_project_wheels(tmp_path)
    built = build_reachy_a05_bundle(
        wheel_paths=(contracts, edge),
        runtime_python_executable="/venvs/apps_venv/bin/python3",
        source_commit="a" * 40,
        capability_report_sha256="c" * 64,
        commissioning_state_sha256="d" * 64,
        runtime_inventory_sha256="e" * 64,
        dispatcher_sha256="f" * 64,
    )
    bundle = tmp_path / "reachy-a05-bundle.zip"
    bundle.write_bytes(built.archive_bytes)
    Path(str(bundle) + ".json").write_text(
        json.dumps(built.descriptor.model_dump(mode="python"), sort_keys=True),
        encoding="utf-8",
    )
    return bundle, built.bundle_sha256


def _write_decommission_proof(tmp_path: Path) -> tuple[Path, bytes]:
    raw = b'{"fixture":"signed-proof-boundary"}'
    path = tmp_path / "reachy-a05-decommission-proof.json"
    path.write_bytes(raw)
    path.chmod(0o600)
    return path, raw


def _write_decommission_verifier_key(tmp_path: Path) -> tuple[Path, bytes]:
    raw = b"K" * 32
    path = tmp_path / "reachy-a05-decommission-verifier.pub"
    path.write_bytes(raw)
    path.chmod(0o600)
    return path, raw


def _write_decommission_signer_key(tmp_path: Path) -> tuple[Path, bytes]:
    raw = b"H" * 32
    path = tmp_path / "reachy-a05-decommission-verifier.key"
    path.write_bytes(raw)
    path.chmod(0o600)
    return path, raw


def test_reachy_deploy_a05_dry_run_inspects_bundle_without_physical_claim(
    tmp_path: Path,
) -> None:
    bundle, bundle_sha256 = _write_bundle(tmp_path)

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle), "--dry-run"])

    assert result.exit_code == 0
    assert result.stdout == f"bundle_sha256={bundle_sha256}\nphysical_deploy=not_run\n"
    assert result.stderr == ""


def test_reachy_deploy_a05_dry_run_rejects_descriptor_archive_digest_mismatch(
    tmp_path: Path,
) -> None:
    bundle, _bundle_sha256 = _write_bundle(tmp_path)
    descriptor_path = Path(str(bundle) + ".json")
    descriptor = json.loads(descriptor_path.read_text(encoding="utf-8"))
    descriptor["archive_sha256"] = "0" * 64
    descriptor_path.write_text(json.dumps(descriptor, sort_keys=True), encoding="utf-8")

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle), "--dry-run"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-bundle-rejected\n"


def test_reachy_deploy_a05_without_dry_run_refuses_to_claim_physical_work() -> None:
    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", "missing.zip"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-physical-supervision-required\n"


def test_reachy_remove_and_decommission_dry_runs_remain_non_effectful() -> None:
    digest = "a" * 64
    runner = CliRunner()

    removal = runner.invoke(
        app,
        ["reachy", "remove-a05", "--bundle-sha256", digest, "--dry-run"],
    )
    decommission = runner.invoke(app, ["reachy", "decommission-a05", "--dry-run"])

    assert removal.exit_code == 0
    assert removal.stdout == f"bundle_sha256={digest}\nphysical_removal=not_run\n"
    assert removal.stderr == ""
    assert decommission.exit_code == 0
    assert decommission.stdout == "physical_decommission=not_run\n"
    assert decommission.stderr == ""


def test_reachy_deploy_a05_routes_validated_artifact_stream_to_physical_runtime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle, bundle_sha256 = _write_bundle(tmp_path)
    calls: list[tuple[object, bytes]] = []

    class Runtime:
        async def deploy(self, *, bundle: object, artifact_bytes: bytes):
            calls.append((bundle, artifact_bytes))
            return ReachyA05DeploymentResult(
                status=ReachyA05StateStatus.ACTIVE,
                state_generation=5,
                bundle_sha256=bundle_sha256,
            )

        async def remove(self, *, bundle_sha256: str):
            raise AssertionError

        async def decommission(self):
            raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(
        reachy_commands,
        "build_reachy_a05_cli_runtime",
        Runtime,
    )

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle)])

    assert result.exit_code == 0
    assert result.stdout == (
        f"bundle_sha256={bundle_sha256}\nstate_generation=5\nphysical_deploy=completed\n"
    )
    assert result.stderr == ""
    assert len(calls) == 1
    descriptor, artifact_bytes = calls[0]
    assert descriptor.bundle_sha256 == bundle_sha256
    assert artifact_bytes == b"".join(
        zipfile.ZipFile(bundle).read(name) for name in zipfile.ZipFile(bundle).namelist()
    )


def test_reachy_remove_a05_routes_exact_active_digest_to_physical_runtime(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    digest = "a" * 64
    calls: list[str] = []

    class Runtime:
        async def deploy(self, *, bundle: object, artifact_bytes: bytes):
            raise AssertionError

        async def remove(self, *, bundle_sha256: str):
            calls.append(bundle_sha256)
            return ReachyA05DeploymentResult(
                status=ReachyA05StateStatus.REMOVED,
                state_generation=10,
                bundle_sha256=bundle_sha256,
            )

        async def decommission(self):
            raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(
        reachy_commands,
        "build_reachy_a05_cli_runtime",
        Runtime,
    )

    result = CliRunner().invoke(
        app,
        ["reachy", "remove-a05", "--bundle-sha256", digest],
    )

    assert result.exit_code == 0
    assert result.stdout == (
        f"bundle_sha256={digest}\nstate_generation=10\nphysical_removal=completed\n"
    )
    assert result.stderr == ""
    assert calls == [digest]


def test_reachy_physical_runtime_rejects_without_exact_opt_in_before_construction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle, _bundle_sha256 = _write_bundle(tmp_path)
    constructed = False

    def build_runtime():
        nonlocal constructed
        constructed = True
        raise AssertionError

    monkeypatch.setattr(reachy_commands, "build_reachy_a05_cli_runtime", build_runtime)

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle)])

    assert result.exit_code == 70
    assert result.stderr == "reachy-a05-physical-supervision-required\n"
    assert constructed is False


def test_reachy_deploy_rejects_partial_runtime_before_dispatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle, _bundle_sha256 = _write_bundle(tmp_path)
    called = False

    class Runtime:
        async def deploy(self, *, bundle: object, artifact_bytes: bytes):
            nonlocal called
            called = True
            raise AssertionError

        async def decommission(self):
            raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_cli_runtime", Runtime)

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle)])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-runtime-unavailable\n"
    assert called is False


def test_reachy_deploy_rejects_wrong_terminal_status_without_partial_success_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle, bundle_sha256 = _write_bundle(tmp_path)

    class Runtime:
        async def deploy(self, *, bundle: object, artifact_bytes: bytes):
            return ReachyA05DeploymentResult(
                status=ReachyA05StateStatus.REMOVED,
                state_generation=5,
                bundle_sha256=bundle_sha256,
            )

        async def remove(self, *, bundle_sha256: str):
            raise AssertionError

        async def decommission(self):
            raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_cli_runtime", Runtime)

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle)])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-runtime-rejected\n"


@pytest.mark.parametrize("state_generation", [0, JCS_MAX_SAFE_INTEGER + 1])
def test_reachy_deploy_rejects_out_of_contract_generation_without_partial_success_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    state_generation: int,
) -> None:
    bundle, bundle_sha256 = _write_bundle(tmp_path)

    class Runtime:
        async def deploy(self, *, bundle: object, artifact_bytes: bytes):
            return ReachyA05DeploymentResult(
                status=ReachyA05StateStatus.ACTIVE,
                state_generation=state_generation,
                bundle_sha256=bundle_sha256,
            )

        async def remove(self, *, bundle_sha256: str):
            raise AssertionError

        async def decommission(self):
            raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_cli_runtime", Runtime)

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle)])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-runtime-rejected\n"


def test_reachy_remove_rejects_wrong_terminal_status_without_partial_success_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    digest = "a" * 64

    class Runtime:
        async def deploy(self, *, bundle: object, artifact_bytes: bytes):
            raise AssertionError

        async def remove(self, *, bundle_sha256: str):
            return ReachyA05DeploymentResult(
                status=ReachyA05StateStatus.ACTIVE,
                state_generation=5,
                bundle_sha256=bundle_sha256,
            )

        async def decommission(self):
            raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_cli_runtime", Runtime)

    result = CliRunner().invoke(
        app,
        ["reachy", "remove-a05", "--bundle-sha256", digest],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-runtime-rejected\n"


def test_reachy_deploy_failure_emits_no_partial_bundle_success_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle, _bundle_sha256 = _write_bundle(tmp_path)

    class Runtime:
        async def deploy(self, *, bundle: object, artifact_bytes: bytes):
            raise ReachyA05DeploymentError

        async def remove(self, *, bundle_sha256: str):
            raise AssertionError

        async def decommission(self):
            raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_cli_runtime", Runtime)

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle)])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-deploy-rejected\n"


def test_reachy_deploy_rejects_archive_above_bounded_input_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle, _bundle_sha256 = _write_bundle(tmp_path)
    monkeypatch.setattr(
        reachy_commands,
        "_MAX_BUNDLE_ARCHIVE_BYTES",
        bundle.stat().st_size - 1,
        raising=False,
    )

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle), "--dry-run"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-bundle-rejected\n"


def test_reachy_deploy_rejects_aggregate_artifact_stream_above_limit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle, _bundle_sha256 = _write_bundle(tmp_path)
    descriptor = ReachyA05BundleDescriptor.model_validate_json(
        Path(str(bundle) + ".json").read_bytes(),
        strict=True,
    )
    aggregate_size = sum(artifact.size for artifact in descriptor.parsed_stage_payload.artifacts)
    monkeypatch.setattr(
        reachy_commands,
        "_MAX_BUNDLE_ARTIFACT_BYTES",
        aggregate_size - 1,
        raising=False,
    )

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle), "--dry-run"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-bundle-rejected\n"


def test_reachy_deploy_rejects_compressed_archive_even_when_digests_match(
    tmp_path: Path,
) -> None:
    bundle, _bundle_sha256 = _write_bundle(tmp_path)
    descriptor_path = Path(str(bundle) + ".json")
    descriptor = json.loads(descriptor_path.read_text(encoding="utf-8"))
    with zipfile.ZipFile(bundle) as original:
        members = [(info, original.read(info.filename)) for info in original.infolist()]
    compressed = BytesIO()
    with zipfile.ZipFile(compressed, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for info, body in members:
            replacement = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            replacement.external_attr = info.external_attr
            replacement.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(replacement, body)
    bundle.write_bytes(compressed.getvalue())
    descriptor["archive_sha256"] = hashlib.sha256(compressed.getvalue()).hexdigest()
    descriptor_path.write_text(json.dumps(descriptor, sort_keys=True), encoding="utf-8")

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle), "--dry-run"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-bundle-rejected\n"


def test_reachy_deploy_rejects_symlinked_bundle_input(tmp_path: Path) -> None:
    bundle, _bundle_sha256 = _write_bundle(tmp_path)
    link = tmp_path / "reachy-a05-link.zip"
    link.symlink_to(bundle)
    Path(str(link) + ".json").symlink_to(Path(str(bundle) + ".json"))

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(link), "--dry-run"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-bundle-rejected\n"


def test_reachy_decommission_without_dry_run_refuses_before_runtime_construction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    constructed = False

    def build_runtime():
        nonlocal constructed
        constructed = True
        raise AssertionError

    monkeypatch.setattr(reachy_commands, "build_reachy_a05_cli_runtime", build_runtime)

    result = CliRunner().invoke(app, ["reachy", "decommission-a05"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-physical-supervision-required\n"
    assert constructed is False


def test_reachy_decommission_requires_private_proof_before_runtime_construction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    constructed = False

    def build_runtime(*, decommission_proof: bytes, verifier_public_key_bytes: bytes):
        del decommission_proof, verifier_public_key_bytes
        nonlocal constructed
        constructed = True
        raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_decommission_runtime", build_runtime)

    result = CliRunner().invoke(app, ["reachy", "decommission-a05"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-decommission-proof-required\n"
    assert constructed is False


def test_reachy_decommission_requires_trusted_verifier_key_before_runtime_construction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    constructed = False
    proof_path, _expected_proof = _write_decommission_proof(tmp_path)

    def build_runtime(*, decommission_proof: bytes, verifier_public_key_bytes: bytes):
        del decommission_proof, verifier_public_key_bytes
        nonlocal constructed
        constructed = True
        raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_decommission_runtime", build_runtime)

    result = CliRunner().invoke(
        app,
        ["reachy", "decommission-a05", "--proof", str(proof_path)],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-decommission-verifier-key-required\n"
    assert constructed is False


def test_build_reachy_decommission_runtime_injects_signed_proof_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    proof = b'{"fixture":"signed-proof"}'
    verifier_key = b"K" * 32
    constructed: list[tuple[bytes, bytes]] = []

    class Decommissioner:
        def __init__(
            self,
            proof_bytes: bytes,
            *,
            verifier_public_key_bytes: bytes,
        ) -> None:
            constructed.append((proof_bytes, verifier_public_key_bytes))

        async def decommission(self, *, state: object, operation_id: object):
            raise AssertionError

    monkeypatch.setattr(
        reachy_commands.ReachyA05CommissioningRepository,
        "from_login_home",
        lambda: repository,
    )
    monkeypatch.setattr(
        reachy_commands,
        "ReachyA05ProofFileDecommissioner",
        Decommissioner,
    )

    runtime = reachy_commands.build_reachy_a05_decommission_runtime(
        decommission_proof=proof,
        verifier_public_key_bytes=verifier_key,
    )

    assert type(runtime) is ReachyA05PhysicalRuntime
    assert callable(getattr(runtime._make_decommissioner(), "decommission", None))
    assert constructed == [(proof, verifier_key)]


def test_build_reachy_decommission_runtime_injects_local_ceremony_boundary(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = private_repository(tmp_path)
    verifier_private_key = b"H" * 32
    runner = Path("/usr/local/bin/reachy-a05-decommission-ceremony")
    constructed_observers: list[tuple[str, ...]] = []
    constructed_decommissioners: list[tuple[object, object, str]] = []

    class Observer:
        def __init__(self, argv: tuple[str, ...]) -> None:
            constructed_observers.append(argv)

    class Decommissioner:
        def __init__(
            self,
            *,
            observer: object,
            signer: object,
            verifier_key_id: str,
        ) -> None:
            constructed_decommissioners.append((observer, signer, verifier_key_id))

        async def decommission(self, *, state: object, operation_id: object):
            raise AssertionError

    monkeypatch.setattr(
        reachy_commands.ReachyA05CommissioningRepository,
        "from_login_home",
        lambda: repository,
    )
    monkeypatch.setattr(
        reachy_commands,
        "ReachyA05LocalCeremonyCommandObserver",
        Observer,
    )
    monkeypatch.setattr(
        reachy_commands,
        "ReachyA05SignedCeremonyDecommissioner",
        Decommissioner,
    )

    runtime = reachy_commands.build_reachy_a05_ceremony_decommission_runtime(
        ceremony_runner=runner,
        verifier_private_key_bytes=verifier_private_key,
    )

    assert type(runtime) is ReachyA05PhysicalRuntime
    assert callable(getattr(runtime._make_decommissioner(), "decommission", None))
    assert constructed_observers == [(str(runner),)]
    assert len(constructed_decommissioners) == 1
    assert constructed_decommissioners[0][2] == "ed25519:reachy-a05-host:v1"


def test_reachy_decommission_routes_to_physical_runtime_after_opt_in(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0
    proof_payloads: list[bytes] = []
    verifier_key_payloads: list[bytes] = []
    proof_path, expected_proof = _write_decommission_proof(tmp_path)
    verifier_key_path, expected_verifier_key = _write_decommission_verifier_key(tmp_path)

    class Runtime:
        async def deploy(self, *, bundle: object, artifact_bytes: bytes):
            raise AssertionError

        async def remove(self, *, bundle_sha256: str):
            raise AssertionError

        async def decommission(self):
            nonlocal calls
            calls += 1
            return ReachyA05DecommissionResult(
                status=ReachyA05StateStatus.REVOKED,
                state_generation=11,
                revocation_proof_sha256="d" * 64,
                decommission="passed",
                daemon_health="passed",
                already_decommissioned=False,
            )

    def build_runtime(
        *,
        decommission_proof: bytes,
        verifier_public_key_bytes: bytes,
    ) -> Runtime:
        proof_payloads.append(decommission_proof)
        verifier_key_payloads.append(verifier_public_key_bytes)
        return Runtime()

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_decommission_runtime", build_runtime)

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "decommission-a05",
            "--proof",
            str(proof_path),
            "--verifier-public-key",
            str(verifier_key_path),
        ],
    )

    assert result.exit_code == 0
    assert result.stdout == (
        "state_generation=11\n"
        "decommission=passed\n"
        "physical_decommission=completed\n"
        "daemon_health=passed\n"
    )
    assert result.stderr == ""
    assert calls == 1
    assert proof_payloads == [expected_proof]
    assert verifier_key_payloads == [expected_verifier_key]


def test_reachy_decommission_routes_installed_ceremony_runtime_after_opt_in(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0
    ceremony_requests: list[tuple[Path, bytes]] = []
    runner_path = Path("/usr/local/bin/reachy-a05-decommission-ceremony")
    signer_path, signer_key = _write_decommission_signer_key(tmp_path)

    class Runtime:
        async def deploy(self, *, bundle: object, artifact_bytes: bytes):
            raise AssertionError

        async def remove(self, *, bundle_sha256: str):
            raise AssertionError

        async def decommission(self):
            nonlocal calls
            calls += 1
            return ReachyA05DecommissionResult(
                status=ReachyA05StateStatus.REVOKED,
                state_generation=11,
                revocation_proof_sha256="d" * 64,
                decommission="passed",
                daemon_health="passed",
                already_decommissioned=False,
            )

    def build_runtime(
        *,
        ceremony_runner: Path,
        verifier_private_key_bytes: bytes,
    ) -> Runtime:
        ceremony_requests.append((ceremony_runner, verifier_private_key_bytes))
        return Runtime()

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(
        reachy_commands,
        "build_reachy_a05_ceremony_decommission_runtime",
        build_runtime,
    )

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "decommission-a05",
            "--ceremony-runner",
            str(runner_path),
            "--verifier-private-key",
            str(signer_path),
        ],
    )

    assert result.exit_code == 0
    assert result.stdout == (
        "state_generation=11\n"
        "decommission=passed\n"
        "physical_decommission=completed\n"
        "daemon_health=passed\n"
    )
    assert result.stderr == ""
    assert calls == 1
    assert ceremony_requests == [(runner_path, signer_key)]


def test_reachy_decommission_rejects_mixed_proof_and_ceremony_modes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proof_path, _expected_proof = _write_decommission_proof(tmp_path)
    verifier_key_path, _expected_verifier_key = _write_decommission_verifier_key(tmp_path)
    signer_path, _signer_key = _write_decommission_signer_key(tmp_path)
    constructed = False

    def build_runtime(*_args: object, **_kwargs: object):
        nonlocal constructed
        constructed = True
        raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_decommission_runtime", build_runtime)
    monkeypatch.setattr(
        reachy_commands,
        "build_reachy_a05_ceremony_decommission_runtime",
        build_runtime,
    )

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "decommission-a05",
            "--proof",
            str(proof_path),
            "--verifier-public-key",
            str(verifier_key_path),
            "--ceremony-runner",
            "/usr/local/bin/reachy-a05-decommission-ceremony",
            "--verifier-private-key",
            str(signer_path),
        ],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-decommission-mode-rejected\n"
    assert constructed is False


def test_reachy_decommission_rejects_partial_runtime_before_dispatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proof_path, _expected_proof = _write_decommission_proof(tmp_path)
    verifier_key_path, _expected_verifier_key = _write_decommission_verifier_key(tmp_path)

    class Runtime:
        async def deploy(self, *, bundle: object, artifact_bytes: bytes):
            raise AssertionError

        async def remove(self, *, bundle_sha256: str):
            raise AssertionError

    def build_runtime(
        *,
        decommission_proof: bytes,
        verifier_public_key_bytes: bytes,
    ) -> Runtime:
        del decommission_proof, verifier_public_key_bytes
        return Runtime()

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_decommission_runtime", build_runtime)

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "decommission-a05",
            "--proof",
            str(proof_path),
            "--verifier-public-key",
            str(verifier_key_path),
        ],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-runtime-unavailable\n"


def test_reachy_decommission_failure_emits_no_partial_success_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proof_path, _expected_proof = _write_decommission_proof(tmp_path)
    verifier_key_path, _expected_verifier_key = _write_decommission_verifier_key(tmp_path)

    class Runtime:
        async def deploy(self, *, bundle: object, artifact_bytes: bytes):
            raise AssertionError

        async def remove(self, *, bundle_sha256: str):
            raise AssertionError

        async def decommission(self):
            raise ReachyA05DeploymentError

    def build_runtime(
        *,
        decommission_proof: bytes,
        verifier_public_key_bytes: bytes,
    ) -> Runtime:
        del decommission_proof, verifier_public_key_bytes
        return Runtime()

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_decommission_runtime", build_runtime)

    result = CliRunner().invoke(
        app,
        [
            "reachy",
            "decommission-a05",
            "--proof",
            str(proof_path),
            "--verifier-public-key",
            str(verifier_key_path),
        ],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-decommission-rejected\n"
