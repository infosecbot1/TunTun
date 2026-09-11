from __future__ import annotations

import hashlib
import json
import zipfile
from io import BytesIO
from pathlib import Path

import pytest
import tuntun_core.cli.commands.reachy as reachy_commands
from tuntun_contracts.base import JCS_MAX_SAFE_INTEGER, canonical_mapping_bytes
from tuntun_core.adapters.reachy.commissioning import ReachyA05StateStatus
from tuntun_core.adapters.reachy.deploy_a05 import (
    ReachyA05BundleDescriptor,
    ReachyA05DeploymentError,
    ReachyA05DeploymentResult,
)
from tuntun_core.cli.main import app
from typer.testing import CliRunner

from scripts.build_reachy_a05_bundle import build_reachy_a05_bundle

RUNTIME_PACKAGES = (
    {"name": "python", "version": "3.12.8"},
    {"name": "reachy-mini", "version": "1.2.3"},
    {"name": "websockets", "version": "15.0.1"},
)
RUNTIME_INVENTORY_SHA256 = hashlib.sha256(
    canonical_mapping_bytes({"runtime_packages": RUNTIME_PACKAGES})
).hexdigest()
EDGE_PTT_MODULE = (
    b"def main():\n"
    b"    return 0\n\n"
    b"def ptt():\n"
    b"    raise SystemExit(main())\n\n"
    b'if __name__ == "__main__":\n'
    b"    raise SystemExit(main())\n"
)
EDGE_WAKE_MODULE = (
    b"def main():\n"
    b"    return 0\n\n"
    b"def wake():\n"
    b"    raise SystemExit(main())\n\n"
    b'if __name__ == "__main__":\n'
    b"    raise SystemExit(main())\n"
)


def _wheel_bytes(
    distribution: str,
    *,
    root_is_purelib: bool = True,
    tag: str = "py3-none-any",
    native_member: str | None = None,
) -> bytes:
    output = BytesIO()
    wheel_metadata = (
        "Wheel-Version: 1.0\n"
        "Generator: tuntun-test\n"
        f"Root-Is-Purelib: {str(root_is_purelib).lower()}\n"
        f"Tag: {tag}\n"
    ).encode()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr(f"{distribution}-0.1.0.dev0.dist-info/WHEEL", wheel_metadata)
        archive.writestr(f"{distribution}/__init__.py", b"")
        if distribution == "tuntun_edge":
            archive.writestr("tuntun_edge/cli/__init__.py", b"")
            archive.writestr("tuntun_edge/cli/ptt.py", EDGE_PTT_MODULE)
            archive.writestr("tuntun_edge/cli/wake.py", EDGE_WAKE_MODULE)
        if native_member is not None:
            archive.writestr(native_member, b"native")
    return output.getvalue()


def _write_project_wheels(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    contracts = tmp_path / "tuntun_contracts-0.1.0.dev0-py3-none-any.whl"
    edge = tmp_path / "tuntun_edge-0.1.0.dev0-py3-none-any.whl"
    tag = "cp312-cp312-manylinux_2_28_aarch64"
    numpy = tmp_path / f"numpy-2.4.0-{tag}.whl"
    onnxruntime = tmp_path / f"onnxruntime-1.23.2-{tag}.whl"
    contracts.write_bytes(_wheel_bytes("tuntun_contracts"))
    edge.write_bytes(_wheel_bytes("tuntun_edge"))
    numpy.write_bytes(
        _wheel_bytes(
            "numpy",
            root_is_purelib=False,
            tag=tag,
            native_member="numpy/_core/native.so",
        )
    )
    onnxruntime.write_bytes(
        _wheel_bytes(
            "onnxruntime",
            root_is_purelib=False,
            tag=tag,
            native_member="onnxruntime/capi/native.so",
        )
    )
    return contracts, edge, numpy, onnxruntime


def _write_bundle(tmp_path: Path) -> tuple[Path, str]:
    contracts, edge, numpy, onnxruntime = _write_project_wheels(tmp_path)
    built = build_reachy_a05_bundle(
        wheel_paths=(contracts, edge, numpy, onnxruntime),
        runtime_python_executable="/venvs/apps_venv/bin/python3",
        source_commit="a" * 40,
        capability_report_sha256="c" * 64,
        commissioning_state_sha256="d" * 64,
        runtime_inventory_sha256=RUNTIME_INVENTORY_SHA256,
        runtime_packages=RUNTIME_PACKAGES,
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


def test_reachy_deploy_a05_dry_run_does_not_construct_physical_runtime(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle, bundle_sha256 = _write_bundle(tmp_path)
    constructed = False

    def build_runtime() -> object:
        nonlocal constructed
        constructed = True
        raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_cli_runtime", build_runtime)

    result = CliRunner().invoke(app, ["reachy", "deploy-a05", "--bundle", str(bundle), "--dry-run"])

    assert result.exit_code == 0
    assert result.stdout == f"bundle_sha256={bundle_sha256}\nphysical_deploy=not_run\n"
    assert result.stderr == ""
    assert constructed is False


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


def test_reachy_decommission_is_unavailable_after_opt_in_before_runtime_construction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    constructed = False

    def build_runtime():
        nonlocal constructed
        constructed = True
        raise AssertionError

    monkeypatch.setenv("TUNTUN_ALLOW_REACHY_HARDWARE", "1")
    monkeypatch.setattr(reachy_commands, "build_reachy_a05_cli_runtime", build_runtime)

    result = CliRunner().invoke(app, ["reachy", "decommission-a05"])

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-decommission-unavailable\n"
    assert constructed is False


def test_reachy_decommission_rejects_external_proof_completion_path_before_runtime_construction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proof_path, _expected_proof = _write_decommission_proof(tmp_path)
    verifier_key_path, _expected_verifier_key = _write_decommission_verifier_key(tmp_path)
    constructed = False

    def build_runtime(*, decommission_proof: bytes, verifier_public_key_bytes: bytes):
        del decommission_proof, verifier_public_key_bytes
        nonlocal constructed
        constructed = True
        raise AssertionError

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
    assert result.stderr == "reachy-a05-decommission-unavailable\n"
    assert constructed is False


def test_reachy_decommission_rejects_external_runner_completion_path_before_runtime_construction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    signer_path, _signer_key = _write_decommission_signer_key(tmp_path)
    constructed = False

    def build_runtime(*, ceremony_runner: Path, verifier_private_key_bytes: bytes):
        del ceremony_runner, verifier_private_key_bytes
        nonlocal constructed
        constructed = True
        raise AssertionError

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
            "/usr/local/bin/reachy-a05-decommission-ceremony",
            "--verifier-private-key",
            str(signer_path),
        ],
    )

    assert result.exit_code == 70
    assert result.stdout == ""
    assert result.stderr == "reachy-a05-decommission-unavailable\n"
    assert constructed is False


def test_reachy_decommission_rejects_partial_external_proof_path_before_runtime_construction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proof_path, _expected_proof = _write_decommission_proof(tmp_path)
    constructed = False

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
    assert result.stderr == "reachy-a05-decommission-unavailable\n"
    assert constructed is False


def test_build_reachy_decommission_runtime_is_intentionally_unavailable() -> None:
    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        reachy_commands.build_reachy_a05_decommission_runtime(
            decommission_proof=b'{"fixture":"self-attested"}',
            verifier_public_key_bytes=b"K" * 32,
        )


def test_build_reachy_ceremony_decommission_runtime_is_intentionally_unavailable() -> None:
    with pytest.raises(ReachyA05DeploymentError, match="^reachy-a05-deploy-rejected$"):
        reachy_commands.build_reachy_a05_ceremony_decommission_runtime(
            ceremony_runner=Path("/usr/local/bin/reachy-a05-decommission-ceremony"),
            verifier_private_key_bytes=b"H" * 32,
        )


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
    assert result.stderr == "reachy-a05-decommission-unavailable\n"
    assert constructed is False


def test_reachy_decommission_rejects_monkeypatched_runtime_before_dispatch(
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
    assert result.stderr == "reachy-a05-decommission-unavailable\n"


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
    assert result.stderr == "reachy-a05-decommission-unavailable\n"
    assert "passed" not in result.stdout
    assert "physical_decommission=completed" not in result.stdout
