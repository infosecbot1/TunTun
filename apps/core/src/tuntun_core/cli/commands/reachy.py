from __future__ import annotations

import asyncio
import hashlib
import os
import stat
import zipfile
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from io import BytesIO
from pathlib import Path
from typing import Annotated

import typer
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_contracts.base import JCS_MAX_SAFE_INTEGER
from tuntun_core.adapters.reachy.commissioning import (
    ReachyA05CommissioningRepository,
    ReachyA05StateStatus,
)
from tuntun_core.adapters.reachy.deploy_a05 import (
    ReachyA05BundleDescriptor,
    ReachyA05DeploymentError,
    ReachyA05DeploymentResult,
)
from tuntun_core.adapters.reachy.materializer import (
    ReachyA05CommissioningMaterializationError,
    materialize_reachy_a05_commissioning,
)
from tuntun_core.adapters.reachy.production_a05 import (
    ReachyA05DecommissionResult,
    ReachyA05LocalCeremonyCommandObserver,
    ReachyA05PhysicalRuntime,
    ReachyA05ProofFileDecommissioner,
    ReachyA05SignedCeremonyDecommissioner,
)
from tuntun_core.config.secure_paths import require_no_unsafe_acl
from tuntun_core.services.reachy.operator import (
    ReachyOperatorReader,
    ReachyOperatorStateUnavailable,
)

reachy_app = typer.Typer(
    no_args_is_help=True,
    help="Inspect the accepted local Reachy operator projection.",
)
_OPERATIONAL_ERROR_MESSAGE = "Reachy qualified state unavailable"
_PHYSICAL_SUPERVISION_REQUIRED = "reachy-a05-physical-supervision-required"
_HARDWARE_OPT_IN_ENV = "TUNTUN_ALLOW_REACHY_HARDWARE"
_MAX_BUNDLE_DESCRIPTOR_BYTES = 256 * 1024
_MAX_BUNDLE_ARTIFACT_BYTES = 256 * 1024 * 1024
_MAX_BUNDLE_ARCHIVE_BYTES = _MAX_BUNDLE_ARTIFACT_BYTES + 1024 * 1024
_MAX_COMMISSIONING_INPUT_BYTES = 65_536
_MAX_DECOMMISSION_PROOF_BYTES = 4096
_DECOMMISSION_CEREMONY_VERIFIER_KEY_ID = "ed25519:reachy-a05-host:v1"
_READ_FLAGS = os.O_RDONLY | os.O_CLOEXEC | getattr(os, "O_NOFOLLOW", 0)


@dataclass(frozen=True, slots=True)
class _LoadedBundle:
    descriptor: ReachyA05BundleDescriptor
    artifact_bytes: bytes


class CompatibilityField(StrEnum):
    SDK = "sdk"
    DAEMON = "daemon"
    PYTHON_VERSION = "python-version"
    PYTHON_ABI = "python-abi"
    WHEEL_PLATFORM = "wheel-platform"
    SELECTED_WHEEL_TAG = "selected-wheel-tag"
    PYTHON_EXECUTABLE = "python-executable"


def _emit_value(operation: Callable[[], str]) -> None:
    try:
        typer.echo(operation())
    except ReachyOperatorStateUnavailable:
        typer.echo(_OPERATIONAL_ERROR_MESSAGE, err=True)
        raise typer.Exit(code=70) from None


@reachy_app.command("compatibility")
def compatibility(
    field: Annotated[
        CompatibilityField,
        typer.Option(
            "--field",
            case_sensitive=True,
            help="Closed Reachy compatibility field to print.",
        ),
    ],
) -> None:
    """Print one accepted Reachy compatibility value."""
    reader = ReachyOperatorReader.from_fixed_owner_file()
    _emit_value(lambda: reader.compatibility_field(field.value))


@reachy_app.command("commissioned-ssh-target")
def commissioned_ssh_target(
    numeric: Annotated[
        bool,
        typer.Option("--numeric", help="Require a numeric RFC1918 Reachy address."),
    ] = False,
    plain: Annotated[
        bool,
        typer.Option("--plain", help="Emit only the ssh target and trailing newline."),
    ] = False,
) -> None:
    """Print the accepted numeric Reachy SSH target."""
    if not numeric or not plain:
        raise typer.BadParameter("--numeric and --plain are required")
    reader = ReachyOperatorReader.from_fixed_owner_file()
    _emit_value(reader.commissioned_numeric_ssh_target)


@reachy_app.command("prepare-a05")
def prepare_a05(
    input_path: Annotated[
        Path,
        typer.Option(
            "--input",
            help="Owner-prepared offline A0.5 preparation descriptor.",
        ),
    ],
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run",
            help="Validate descriptor and source artifacts without publishing preparation intent.",
        ),
    ] = False,
) -> None:
    """Materialize offline A0.5 preparation intent without hardware or network I/O."""

    try:
        raw = _read_private_commissioning_input_file(input_path)
        repository = build_reachy_a05_commissioning_repository()
        result = materialize_reachy_a05_commissioning(
            raw,
            repository=repository,
            dry_run=dry_run,
        )
    except (
        OSError,
        PermissionError,
        ReachyA05CommissioningMaterializationError,
        TypeError,
        ValueError,
    ):
        typer.echo("reachy-a05-preparation-rejected", err=True)
        raise typer.Exit(code=70) from None
    for line in result.public_lines():
        typer.echo(line)


@reachy_app.command("deploy-a05")
def deploy_a05(
    bundle: Annotated[
        Path,
        typer.Option("--bundle", help="Reachy A0.5 bundle archive produced offline."),
    ],
    dry_run: Annotated[
        bool,
        typer.Option(
            "--dry-run", help="Inspect the bundle descriptor without SSH or hardware I/O."
        ),
    ] = False,
) -> None:
    """Inspect or physically deploy the disposable A0.5 bundle."""
    if not dry_run:
        _require_physical_supervision()
    loaded = _load_bundle(bundle)
    descriptor = loaded.descriptor
    if dry_run:
        typer.echo(f"bundle_sha256={descriptor.bundle_sha256}")
        typer.echo("physical_deploy=not_run")
        return
    runtime = _build_physical_runtime()
    try:
        result = asyncio.run(
            runtime.deploy(
                bundle=descriptor,
                artifact_bytes=loaded.artifact_bytes,
            )
        )
    except (ReachyA05DeploymentError, OSError, PermissionError, RuntimeError, ValueError):
        typer.echo("reachy-a05-deploy-rejected", err=True)
        raise typer.Exit(code=70) from None
    _require_physical_result(
        result,
        expected_bundle_sha256=descriptor.bundle_sha256,
        expected_status=ReachyA05StateStatus.ACTIVE,
    )
    typer.echo(f"bundle_sha256={descriptor.bundle_sha256}")
    typer.echo(f"state_generation={result.state_generation}")
    typer.echo("physical_deploy=completed")


@reachy_app.command("remove-a05")
def remove_a05(
    bundle_sha256: Annotated[
        str,
        typer.Option("--bundle-sha256", help="Exact active bundle digest to remove."),
    ],
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Validate the digest without SSH or hardware I/O."),
    ] = False,
) -> None:
    """Prepare the safe removal command for the disposable A0.5 generation."""
    if not dry_run:
        _require_physical_supervision()
    if not _is_sha256(bundle_sha256):
        typer.echo("reachy-a05-bundle-rejected", err=True)
        raise typer.Exit(code=70)
    if dry_run:
        typer.echo(f"bundle_sha256={bundle_sha256}")
        typer.echo("physical_removal=not_run")
        return
    runtime = _build_physical_runtime()
    try:
        result = asyncio.run(runtime.remove(bundle_sha256=bundle_sha256))
    except (ReachyA05DeploymentError, OSError, PermissionError, RuntimeError, ValueError):
        typer.echo("reachy-a05-remove-rejected", err=True)
        raise typer.Exit(code=70) from None
    _require_physical_result(
        result,
        expected_bundle_sha256=bundle_sha256,
        expected_status=ReachyA05StateStatus.REMOVED,
    )
    typer.echo(f"bundle_sha256={bundle_sha256}")
    typer.echo(f"state_generation={result.state_generation}")
    typer.echo("physical_removal=completed")


@reachy_app.command("decommission-a05")
def decommission_a05(
    proof: Annotated[
        Path | None,
        typer.Option(
            "--proof",
            help=(
                "Owner-private canonical decommission proof from the attended "
                "vendor/local ceremony."
            ),
        ),
    ] = None,
    verifier_public_key: Annotated[
        Path | None,
        typer.Option(
            "--verifier-public-key",
            help=(
                "Owner-controlled raw Ed25519 public key for the trusted attended "
                "decommission verifier."
            ),
        ),
    ] = None,
    ceremony_runner: Annotated[
        Path | None,
        typer.Option(
            "--ceremony-runner",
            help=(
                "Absolute local attended ceremony command that performs and observes "
                "Reachy-side decommission before signing."
            ),
        ),
    ] = None,
    verifier_private_key: Annotated[
        Path | None,
        typer.Option(
            "--verifier-private-key",
            help=(
                "Owner-private raw Ed25519 signing key whose public key is pinned in "
                "commissioning state."
            ),
        ),
    ] = None,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Print the non-effectful decommission gate status."),
    ] = False,
) -> None:
    """Finalize the attended A0.5 decommission after remote absence was proved."""
    if not dry_run:
        _require_physical_supervision()
    if dry_run:
        typer.echo("physical_decommission=not_run")
        return
    proof_mode = proof is not None or verifier_public_key is not None
    ceremony_mode = ceremony_runner is not None or verifier_private_key is not None
    if proof_mode and ceremony_mode:
        typer.echo("reachy-a05-decommission-mode-rejected", err=True)
        raise typer.Exit(code=70)
    if ceremony_mode:
        if ceremony_runner is None:
            typer.echo("reachy-a05-decommission-ceremony-runner-required", err=True)
            raise typer.Exit(code=70)
        if verifier_private_key is None:
            typer.echo("reachy-a05-decommission-signer-key-required", err=True)
            raise typer.Exit(code=70)
        try:
            verifier_private_key_bytes = _read_private_decommission_verifier_key_file(
                verifier_private_key
            )
        except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
            typer.echo("reachy-a05-decommission-signer-key-rejected", err=True)
            raise typer.Exit(code=70) from None
        runtime = _build_ceremony_decommission_runtime(
            ceremony_runner=ceremony_runner,
            verifier_private_key_bytes=verifier_private_key_bytes,
        )
    elif proof is None:
        typer.echo("reachy-a05-decommission-proof-required", err=True)
        raise typer.Exit(code=70)
    elif verifier_public_key is None:
        typer.echo("reachy-a05-decommission-verifier-key-required", err=True)
        raise typer.Exit(code=70)
    else:
        try:
            decommission_proof = _read_private_decommission_proof_file(proof)
            verifier_public_key_bytes = _read_private_decommission_verifier_key_file(
                verifier_public_key
            )
        except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
            typer.echo("reachy-a05-decommission-proof-rejected", err=True)
            raise typer.Exit(code=70) from None
        runtime = _build_decommission_runtime(
            decommission_proof=decommission_proof,
            verifier_public_key_bytes=verifier_public_key_bytes,
        )
    try:
        result = asyncio.run(runtime.decommission())
    except (ReachyA05DeploymentError, OSError, PermissionError, RuntimeError, ValueError):
        typer.echo("reachy-a05-decommission-rejected", err=True)
        raise typer.Exit(code=70) from None
    _require_decommission_result(result)
    typer.echo(f"state_generation={result.state_generation}")
    typer.echo(f"decommission={result.decommission}")
    typer.echo("physical_decommission=completed")
    typer.echo(f"daemon_health={result.daemon_health}")


def _load_bundle(bundle: Path) -> _LoadedBundle:
    try:
        bundle_bytes = _read_stable_regular_file(bundle, _MAX_BUNDLE_ARCHIVE_BYTES)
        raw = _read_stable_regular_file(
            Path(str(bundle) + ".json"),
            _MAX_BUNDLE_DESCRIPTOR_BYTES,
        )
        descriptor = ReachyA05BundleDescriptor.model_validate_json(raw, strict=True)
        artifact_bytes = _require_bundle_archive_matches_descriptor(bundle_bytes, descriptor)
        return _LoadedBundle(descriptor=descriptor, artifact_bytes=artifact_bytes)
    except Exception:
        typer.echo("reachy-a05-bundle-rejected", err=True)
        raise typer.Exit(code=70) from None


def _require_bundle_archive_matches_descriptor(
    bundle_bytes: bytes,
    descriptor: ReachyA05BundleDescriptor,
) -> bytes:
    if hashlib.sha256(bundle_bytes).hexdigest() != descriptor.archive_sha256:
        raise ValueError("bundle archive digest mismatch")
    stage_payload = descriptor.parsed_stage_payload
    paths = [artifact.path for artifact in stage_payload.artifacts]
    aggregate_size = sum(artifact.size for artifact in stage_payload.artifacts)
    if len(set(paths)) != len(paths) or not 1 <= aggregate_size <= _MAX_BUNDLE_ARTIFACT_BYTES:
        raise ValueError("bundle archive members rejected")
    artifact_bytes: list[bytes] = []
    with zipfile.ZipFile(BytesIO(bundle_bytes)) as archive:
        infos = archive.infolist()
        if archive.comment or [info.filename for info in infos] != paths:
            raise ValueError("bundle archive members mismatch")
        for artifact, info in zip(stage_payload.artifacts, infos, strict=True):
            expected_mode = 0o100700 if artifact.executable else 0o100644
            archive_mode = info.external_attr >> 16
            if (
                info.is_dir()
                or info.compress_type != zipfile.ZIP_STORED
                or info.flag_bits & 0x1
                or info.extra
                or info.file_size != artifact.size
                or info.compress_size != artifact.size
                or stat.S_IFMT(archive_mode) != stat.S_IFREG
                or stat.S_IMODE(archive_mode) != stat.S_IMODE(expected_mode)
            ):
                raise ValueError("bundle archive mode mismatch")
            with archive.open(info, "r") as member:
                raw = member.read(artifact.size + 1)
            if len(raw) != artifact.size or hashlib.sha256(raw).hexdigest() != artifact.sha256:
                raise ValueError("bundle archive artifact mismatch")
            artifact_bytes.append(raw)
    combined = b"".join(artifact_bytes)
    if hashlib.sha256(combined).hexdigest() != descriptor.artifact_bytes_sha256:
        raise ValueError("bundle artifact stream mismatch")
    return combined


def _read_stable_regular_file(
    path: Path,
    maximum_bytes: int,
    *,
    acl_error_message: str | None = None,
) -> bytes:
    if type(maximum_bytes) is not int or maximum_bytes < 1:
        raise ValueError("invalid file bound")
    fd: int | None = None
    primary: BaseException | None = None
    try:
        named_before = os.stat(path, follow_symlinks=False)
        fd = os.open(path, _READ_FLAGS)
        opened_before = os.fstat(fd)
        _require_same_regular_file(named_before, opened_before)
        if acl_error_message is not None:
            require_no_unsafe_acl(fd, acl_error_message)
        if not 1 <= opened_before.st_size <= maximum_bytes:
            raise ValueError("bounded file input rejected")
        buffer = bytearray()
        while True:
            remaining = maximum_bytes + 1 - len(buffer)
            chunk = os.read(fd, min(65_536, remaining))
            if not chunk:
                break
            buffer.extend(chunk)
            if len(buffer) > maximum_bytes:
                raise ValueError("bounded file input rejected")
        opened_after = os.fstat(fd)
        if acl_error_message is not None:
            require_no_unsafe_acl(fd, acl_error_message)
        named_after = os.stat(path, follow_symlinks=False)
        _require_same_regular_file(named_after, opened_after)
        if len(buffer) != opened_before.st_size or _file_identity(opened_before) != _file_identity(
            opened_after
        ):
            raise PermissionError("unstable file input")
        return bytes(buffer)
    except BaseException as error:
        primary = error
        raise
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                if primary is None:
                    raise PermissionError("file input cleanup failed") from None
                primary.add_note("additional file input cleanup failure")


def _require_same_regular_file(named: os.stat_result, opened: os.stat_result) -> None:
    if (
        not stat.S_ISREG(named.st_mode)
        or not stat.S_ISREG(opened.st_mode)
        or named.st_nlink != 1
        or opened.st_nlink != 1
        or (named.st_dev, named.st_ino) != (opened.st_dev, opened.st_ino)
    ):
        raise PermissionError("unsafe file input")


def _file_identity(value: os.stat_result) -> tuple[int, int, int, int, int]:
    return (
        value.st_dev,
        value.st_ino,
        value.st_size,
        value.st_mtime_ns,
        value.st_ctime_ns,
    )


def _read_private_commissioning_input_file(path: Path) -> bytes:
    _require_no_symlinked_commissioning_input_ancestors(path)
    before = path.stat(follow_symlinks=False)
    _require_owner_private_commissioning_input(before)
    raw = _read_stable_regular_file(
        path,
        _MAX_COMMISSIONING_INPUT_BYTES,
        acl_error_message="unsafe Reachy A0.5 commissioning input",
    )
    after = path.stat(follow_symlinks=False)
    _require_owner_private_commissioning_input(after)
    return raw


def _read_private_decommission_proof_file(path: Path) -> bytes:
    _require_no_symlinked_commissioning_input_ancestors(path)
    before = path.stat(follow_symlinks=False)
    _require_owner_private_commissioning_input(before)
    raw = _read_stable_regular_file(
        path,
        _MAX_DECOMMISSION_PROOF_BYTES,
        acl_error_message="unsafe Reachy A0.5 decommission proof",
    )
    after = path.stat(follow_symlinks=False)
    _require_owner_private_commissioning_input(after)
    return raw


def _read_private_decommission_verifier_key_file(path: Path) -> bytes:
    _require_no_symlinked_commissioning_input_ancestors(path)
    before = path.stat(follow_symlinks=False)
    _require_owner_private_commissioning_input(before)
    raw = _read_stable_regular_file(
        path,
        32,
        acl_error_message="unsafe Reachy A0.5 decommission verifier key",
    )
    after = path.stat(follow_symlinks=False)
    _require_owner_private_commissioning_input(after)
    if len(raw) != 32:
        raise PermissionError("unsafe Reachy A0.5 decommission verifier key")
    return raw


def _require_no_symlinked_commissioning_input_ancestors(path: Path) -> None:
    if not path.is_absolute():
        raise PermissionError("unsafe Reachy A0.5 commissioning input path")
    for parent in path.parents:
        observed = parent.stat(follow_symlinks=False)
        if not stat.S_ISDIR(observed.st_mode):
            raise PermissionError("unsafe Reachy A0.5 commissioning input parent")


def _require_owner_private_commissioning_input(value: os.stat_result) -> None:
    if (
        not stat.S_ISREG(value.st_mode)
        or value.st_uid != os.geteuid()
        or stat.S_IMODE(value.st_mode) != 0o600
        or value.st_nlink != 1
        or not 1 <= value.st_size <= _MAX_COMMISSIONING_INPUT_BYTES
    ):
        raise PermissionError("unsafe Reachy A0.5 commissioning input")


def _physical_supervision_required() -> None:
    typer.echo(_PHYSICAL_SUPERVISION_REQUIRED, err=True)
    raise typer.Exit(code=70)


def _require_physical_supervision() -> None:
    if os.environ.get(_HARDWARE_OPT_IN_ENV) != "1":
        _physical_supervision_required()


def build_reachy_a05_cli_runtime() -> ReachyA05PhysicalRuntime:
    return ReachyA05PhysicalRuntime.from_login_home()


def build_reachy_a05_decommission_runtime(
    *,
    decommission_proof: bytes,
    verifier_public_key_bytes: bytes,
) -> ReachyA05PhysicalRuntime:
    return ReachyA05PhysicalRuntime(
        ReachyA05CommissioningRepository.from_login_home(),
        decommissioner_factory=lambda _repository: ReachyA05ProofFileDecommissioner(
            decommission_proof,
            verifier_public_key_bytes=verifier_public_key_bytes,
        ),
    )


def build_reachy_a05_ceremony_decommission_runtime(
    *,
    ceremony_runner: Path,
    verifier_private_key_bytes: bytes,
) -> ReachyA05PhysicalRuntime:
    signer = Ed25519PrivateKey.from_private_bytes(verifier_private_key_bytes)
    return ReachyA05PhysicalRuntime(
        ReachyA05CommissioningRepository.from_login_home(),
        decommissioner_factory=lambda _repository: ReachyA05SignedCeremonyDecommissioner(
            observer=ReachyA05LocalCeremonyCommandObserver((str(ceremony_runner),)),
            signer=signer,
            verifier_key_id=_DECOMMISSION_CEREMONY_VERIFIER_KEY_ID,
        ),
    )


def build_reachy_a05_commissioning_repository() -> ReachyA05CommissioningRepository:
    return ReachyA05CommissioningRepository.from_login_home()


def _build_physical_runtime() -> ReachyA05PhysicalRuntime:
    try:
        runtime = build_reachy_a05_cli_runtime()
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        typer.echo("reachy-a05-runtime-unavailable", err=True)
        raise typer.Exit(code=70) from None
    if not callable(getattr(runtime, "deploy", None)) or not callable(
        getattr(runtime, "remove", None)
    ):
        typer.echo("reachy-a05-runtime-unavailable", err=True)
        raise typer.Exit(code=70)
    return runtime


def _build_decommission_runtime(
    *,
    decommission_proof: bytes,
    verifier_public_key_bytes: bytes,
) -> ReachyA05PhysicalRuntime:
    try:
        runtime = build_reachy_a05_decommission_runtime(
            decommission_proof=decommission_proof,
            verifier_public_key_bytes=verifier_public_key_bytes,
        )
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        typer.echo("reachy-a05-runtime-unavailable", err=True)
        raise typer.Exit(code=70) from None
    if not callable(getattr(runtime, "decommission", None)):
        typer.echo("reachy-a05-runtime-unavailable", err=True)
        raise typer.Exit(code=70)
    return runtime


def _build_ceremony_decommission_runtime(
    *,
    ceremony_runner: Path,
    verifier_private_key_bytes: bytes,
) -> ReachyA05PhysicalRuntime:
    try:
        runtime = build_reachy_a05_ceremony_decommission_runtime(
            ceremony_runner=ceremony_runner,
            verifier_private_key_bytes=verifier_private_key_bytes,
        )
    except (OSError, PermissionError, RuntimeError, TypeError, ValueError):
        typer.echo("reachy-a05-runtime-unavailable", err=True)
        raise typer.Exit(code=70) from None
    if not callable(getattr(runtime, "decommission", None)):
        typer.echo("reachy-a05-runtime-unavailable", err=True)
        raise typer.Exit(code=70)
    return runtime


def _require_physical_result(
    result: ReachyA05DeploymentResult,
    *,
    expected_bundle_sha256: str,
    expected_status: ReachyA05StateStatus,
) -> None:
    if (
        type(result) is not ReachyA05DeploymentResult
        or type(expected_status) is not ReachyA05StateStatus
        or result.status is not expected_status
        or result.bundle_sha256 != expected_bundle_sha256
        or type(result.state_generation) is not int
        or not 1 <= result.state_generation <= JCS_MAX_SAFE_INTEGER
    ):
        typer.echo("reachy-a05-runtime-rejected", err=True)
        raise typer.Exit(code=70)


def _require_decommission_result(result: ReachyA05DecommissionResult) -> None:
    if (
        type(result) is not ReachyA05DecommissionResult
        or result.status is not ReachyA05StateStatus.REVOKED
        or type(result.state_generation) is not int
        or not 2 <= result.state_generation <= JCS_MAX_SAFE_INTEGER
        or result.decommission != "passed"
        or result.daemon_health != "passed"
    ):
        typer.echo("reachy-a05-runtime-rejected", err=True)
        raise typer.Exit(code=70)


def _is_sha256(value: str) -> bool:
    return len(value) == 64 and all(character in "0123456789abcdef" for character in value)
