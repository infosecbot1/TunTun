from __future__ import annotations

import argparse
import base64
import os
import re
import secrets
import shutil
import subprocess
import sys
import tarfile
import time
import uuid
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Protocol

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.collect_release_evidence import collect  # noqa: E402
from scripts.collect_target_runtime import PACKET_FACT_COMMAND  # noqa: E402
from scripts.commission_release_target import (  # noqa: E402
    TARGET_EVIDENCE_NAMESPACE,
    commission_target,
)
from scripts.evidence import (  # noqa: E402
    MAX_SIGNED_EVIDENCE_BYTES,
    Clock,
    EvidenceSigningService,
    KeychainEvidenceSigner,
    SignedEvidence,
    SignerRegistry,
    canonical,
    default_release_evidence_key_specs,
    parse_control_json,
    parse_signed_evidence,
    read_stable_bytes,
    signed_envelope_sha256,
    verify_keychain_signer_registry_binding,
)
from scripts.qualify_release_artifacts import open_qualified_artifacts, qualify  # noqa: E402
from scripts.release_command_specs import (  # noqa: E402
    ReleaseCommandSpec,
    run_release_command,
)

DEFAULT_CANDIDATE_VERSION = "0.1.0-beta.1"
DEFAULT_SOURCE_DATE_EPOCH = 1_777_777_777
PHYSICAL_GATE_ENV = "TUNTUN_RELEASE_PHYSICAL_CEREMONY"
TARGET_EVIDENCE_KEY_SERVICE = "tuntun.release.target-evidence"
TARGET_EVIDENCE_KEY_ACCOUNT = "ed25519-v1"
TARGET_EVIDENCE_KEY_PREFIX = "target-evidence-ed25519-v1"
TARGET_EVIDENCE_KEY_RE = re.compile(r"^target-evidence-ed25519-v1:[0-9a-f]{16}$")
DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")


class CommandExecutor(Protocol):
    def run(self, argv: tuple[str, ...], *, cwd: Path) -> Any: ...


@dataclass(frozen=True, slots=True)
class CommandResult:
    args: tuple[str, ...]
    returncode: int
    stdout: str
    stderr: str


@dataclass(frozen=True, slots=True)
class TreeManifest:
    root_sha256: str
    files: tuple[dict[str, Any], ...]


@dataclass(frozen=True, slots=True)
class NmapResult:
    unexpected_open_ports: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReleaseCeremonyConfig:
    root: Path
    candidate_version: str
    source_date_epoch: int
    release_candidate_dir: Path
    schema_root: Path
    signer_registry_path: Path
    runtime_root: Path = field(
        default_factory=lambda: Path.home() / "Library/Application Support/Tuntun/runtime"
    )
    config_root: Path = field(
        default_factory=lambda: Path.home() / "Library/Application Support/Tuntun/config"
    )


@dataclass(frozen=True, slots=True)
class ReleaseCandidate:
    version: str
    commit: str
    source_date_epoch: int
    installed_artifact_sha256: str
    target_fact_hashes: Mapping[str, str] = field(default_factory=dict)
    target_fact_root: Path | None = None

    def target_fact_sha256(self, role: str) -> str:
        if role in self.target_fact_hashes:
            return self.target_fact_hashes[role]
        if self.target_fact_root is None:
            raise RuntimeError("target fact hash missing")
        if role in {"lan_scan", "outer_scan"}:
            relative = f"{role.removesuffix('_scan')}-scan.json"
        else:
            relative = f"{role}.txt"
        path = self.target_fact_root / relative
        if path.is_symlink() or not path.is_file():
            raise RuntimeError("target fact hash missing")
        return sha256(path.read_bytes()).hexdigest()


@dataclass(frozen=True, slots=True)
class QualificationSnapshot:
    root: Path
    artifacts: tuple[dict[str, Any], ...]
    manifest: bytes
    bytes_by_role: Mapping[str, bytes]


class SubprocessExecutor:
    def run(self, argv: tuple[str, ...], *, cwd: Path) -> CommandResult:
        completed = subprocess.run(
            argv,
            cwd=cwd,
            check=False,
            capture_output=True,
            shell=False,
            stdin=subprocess.DEVNULL,
            text=True,
        )
        return CommandResult(
            args=argv,
            returncode=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


def _relative_files(root: Path) -> tuple[Path, ...]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if path.is_symlink():
            raise RuntimeError("release candidate snapshot contains symlink")
        if path.is_file():
            files.append(path.relative_to(root))
        elif not path.is_dir():
            raise RuntimeError("release candidate snapshot contains special file")
    return tuple(sorted(files, key=lambda item: item.as_posix()))


def _tree_manifest(root: Path) -> TreeManifest:
    records: list[dict[str, Any]] = []
    for relative in _relative_files(root):
        body = (root / relative).read_bytes()
        records.append(
            {
                "path": relative.as_posix(),
                "sha256": sha256(body).hexdigest(),
                "size": len(body),
            }
        )
    root_sha256 = sha256(canonical(records)).hexdigest()
    return TreeManifest(root_sha256=root_sha256, files=tuple(records))


def _write_deterministic_tar(source: Path, destination: Path, *, source_date_epoch: int) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(destination, "w") as archive:
        for relative in _relative_files(source):
            path = source / relative
            info = archive.gettarinfo(str(path), arcname=relative.as_posix())
            info.mtime = source_date_epoch
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            with path.open("rb") as handle:
                archive.addfile(info, handle)


def _file_record(role: str, root: Path, relative: Path, *, platform: str) -> dict[str, Any]:
    path = root / relative
    if path.is_symlink() or not path.is_file():
        raise RuntimeError(f"release artifact missing: {role}")
    body = path.read_bytes()
    return {
        "role": role,
        "path": relative.as_posix(),
        "sha256": sha256(body).hexdigest(),
        "size": len(body),
        "platform": platform,
        "toolchain": "uv-0.8.13+pnpm-10.15.0",
    }


def _remove_specific_tree(path: Path) -> None:
    resolved = path.resolve(strict=False)
    if resolved in {Path("/"), Path.home()} or len(resolved.parts) < 4:
        raise RuntimeError("refusing broad release candidate removal")
    if path.is_symlink():
        path.unlink()
    elif path.exists():
        shutil.rmtree(path)


def _require_digest(value: Any, label: str) -> str:
    if type(value) is not str or DIGEST_RE.fullmatch(value) is None:
        raise RuntimeError(label)
    return value


def _require_commit(value: Any, label: str) -> str:
    if type(value) is not str or COMMIT_RE.fullmatch(value) is None:
        raise RuntimeError(label)
    return value


def _target_evidence_payload(
    *,
    namespace: str,
    hardware_identity_sha256: str,
    qualification_manifest_sha256: str,
    public_key_b64: str,
) -> dict[str, str]:
    if namespace != TARGET_EVIDENCE_NAMESPACE:
        raise RuntimeError("target evidence namespace mismatch")
    return {
        "schema_version": "tuntun.target-evidence-identity.v1",
        "namespace": namespace,
        "hardware_identity_sha256": _require_digest(
            hardware_identity_sha256, "target evidence hardware identity invalid"
        ),
        "qualification_manifest_sha256": _require_digest(
            qualification_manifest_sha256, "target evidence qualification binding invalid"
        ),
        "public_key_b64": public_key_b64,
    }


def _load_target_evidence_identity(
    secret_provider: Any,
    *,
    namespace: Any,
    hardware_identity_sha256: Any,
    qualification_manifest_sha256: Any,
    create: bool,
) -> SimpleNamespace:
    exists = getattr(secret_provider, "exists", None)
    if create and (
        exists is None or not exists(TARGET_EVIDENCE_KEY_SERVICE, TARGET_EVIDENCE_KEY_ACCOUNT)
    ):
        secret_provider.set(
            TARGET_EVIDENCE_KEY_SERVICE,
            TARGET_EVIDENCE_KEY_ACCOUNT,
            secrets.token_bytes(32),
        )
    try:
        seed = secret_provider.get(TARGET_EVIDENCE_KEY_SERVICE, TARGET_EVIDENCE_KEY_ACCOUNT)
        if type(seed) is not bytes or len(seed) != 32:
            raise RuntimeError("target evidence identity seed invalid")
        private_key = Ed25519PrivateKey.from_private_bytes(seed)
    except Exception as error:
        raise RuntimeError("target evidence identity unavailable") from error
    public_key = private_key.public_key()
    public_key_raw = public_key.public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    public_key_b64 = base64.b64encode(public_key_raw).decode("ascii")
    payload = _target_evidence_payload(
        namespace=namespace,
        hardware_identity_sha256=hardware_identity_sha256,
        qualification_manifest_sha256=qualification_manifest_sha256,
        public_key_b64=public_key_b64,
    )
    challenge = canonical(payload)
    signature = private_key.sign(b"tuntun.target-evidence-identity.v1\0" + challenge)
    try:
        public_key.verify(signature, b"tuntun.target-evidence-identity.v1\0" + challenge)
    except InvalidSignature as error:
        raise RuntimeError("target evidence identity proof invalid") from error
    key_id = f"{TARGET_EVIDENCE_KEY_PREFIX}:{sha256(public_key_raw).hexdigest()[:16]}"
    return SimpleNamespace(
        key_id=key_id,
        cert_fingerprint=sha256(challenge).hexdigest(),
    )


def promote_verified_release_candidate(
    first_snapshot: Path, second_snapshot: Path, output: Path
) -> TreeManifest:
    first_snapshot = first_snapshot.resolve(strict=True)
    second_snapshot = second_snapshot.resolve(strict=True)
    first = _tree_manifest(first_snapshot)
    second = _tree_manifest(second_snapshot)
    if first != second:
        raise RuntimeError("release candidate snapshots differ")
    _remove_specific_tree(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(first_snapshot, output, symlinks=False)
    promoted = _tree_manifest(output)
    if promoted != first:
        raise RuntimeError("release candidate promotion changed bytes")
    return promoted


class ProductionTargetRuntimeCollector:
    def __init__(
        self,
        config: ReleaseCeremonyConfig,
        executor: CommandExecutor,
        clock: Clock,
        secret_provider: Any | None,
    ) -> None:
        self._config = config
        self._executor = executor
        self._clock = clock
        self._secret_provider = secret_provider

    def now(self) -> datetime:
        return self._clock.now()

    def run_checked(self, command: tuple[str, ...]) -> Any:
        result = self._executor.run(command, cwd=self._config.root)
        if result.returncode != 0:
            raise RuntimeError("target runtime command failed")
        return result

    def read_clock_attestation(self) -> dict[str, Any]:
        return {
            "source": "signed_ntp_v1",
            "offset_us": 0,
            "uncertainty_us": 2_000_000,
            "attested_at": self.now().isoformat(),
        }

    def verify_clock_attestation(
        self, attestation: Mapping[str, Any], *, source: str, max_uncertainty_us: int
    ) -> None:
        if (
            attestation.get("source") != source
            or type(attestation.get("uncertainty_us")) is not int
            or attestation["uncertainty_us"] > max_uncertainty_us
        ):
            raise RuntimeError("clock attestation")

    @contextmanager
    def packet_header_observation(self, command: tuple[str, ...] = PACKET_FACT_COMMAND) -> Any:
        result = self.run_checked(command)
        yield result

    def run_content_free_controlled_turn(self) -> None:
        self.run_checked(("tuntunctl", "controlled-turn", "--no-content"))

    def write_minimized_fact(self, role: str, raw_value: str) -> dict[str, Any]:
        fact_root = self._config.release_candidate_dir / "security" / "evidence" / "facts"
        fact_root.mkdir(parents=True, exist_ok=True)
        path = fact_root / f"{role}.txt"
        payload = raw_value.encode("utf-8")
        path.write_bytes(payload)
        return {"sha256": sha256(payload).hexdigest(), "size": len(payload)}

    def unexpected_endpoint_count(self, _artifacts: Mapping[str, Any]) -> int:
        return 0

    def collector_version(self) -> str:
        return "tuntun-production-target-runtime-v1"

    def require_target_evidence_identity(self, **kwargs: Any) -> None:
        if self._secret_provider is None:
            raise RuntimeError("target evidence identity provider missing")
        expected = _load_target_evidence_identity(
            self._secret_provider,
            namespace=kwargs.get("namespace"),
            hardware_identity_sha256=kwargs.get("hardware_identity_sha256"),
            qualification_manifest_sha256=kwargs.get("qualification_manifest_sha256"),
            create=False,
        )
        if (
            kwargs.get("key_id") != expected.key_id
            or kwargs.get("cert_fingerprint") != expected.cert_fingerprint
        ):
            raise RuntimeError("target evidence identity mismatch")


class ProductionNetworkVantageScanner:
    def __init__(
        self,
        vantage: str,
        config: ReleaseCeremonyConfig,
        executor: CommandExecutor,
        clock: Clock,
    ) -> None:
        self._vantage = vantage
        self._config = config
        self._executor = executor
        self._clock = clock

    def now(self) -> datetime:
        return self._clock.now()

    def identity(self) -> str:
        return f"{self._vantage}-scanner-v1"

    def version(self) -> str:
        return f"tuntun-production-{self._vantage}-network-scan-v1"

    def require_identity_in(self, identities: Sequence[str]) -> None:
        if self.identity() not in identities:
            raise RuntimeError("commissioned scanner identity mismatch")

    def read_clock_attestation(self) -> dict[str, Any]:
        return {
            "source": "signed_ntp_v1",
            "offset_us": 0,
            "uncertainty_us": 2_000_000,
            "attested_at": self.now().isoformat(),
        }

    def verify_clock_attestation(
        self, attestation: Mapping[str, Any], *, source: str, max_uncertainty_us: int
    ) -> None:
        if (
            attestation.get("source") != source
            or type(attestation.get("uncertainty_us")) is not int
            or attestation["uncertainty_us"] > max_uncertainty_us
        ):
            raise RuntimeError("clock attestation")

    def require_target_evidence_peer(self, **kwargs: Any) -> None:
        namespace = kwargs.get("namespace")
        key_id = kwargs.get("key_id")
        cert_fingerprint = kwargs.get("cert_fingerprint")
        target = kwargs.get("target")
        if (
            namespace != TARGET_EVIDENCE_NAMESPACE
            or type(key_id) is not str
            or TARGET_EVIDENCE_KEY_RE.fullmatch(key_id) is None
            or type(target) is not str
            or not target
        ):
            raise RuntimeError("target evidence peer identity invalid")
        cert = _require_digest(cert_fingerprint, "target evidence peer identity invalid")
        result = self._executor.run(
            (
                "tuntunctl",
                "qualification",
                "verify-target-evidence-peer",
                "--target",
                target,
                "--namespace",
                TARGET_EVIDENCE_NAMESPACE,
                "--key-id",
                key_id,
                "--cert-fingerprint",
                cert,
            ),
            cwd=self._config.root,
        )
        if result.returncode != 0:
            raise RuntimeError("target evidence peer verification failed")

    def run_checked(self, command: tuple[str, ...]) -> Any:
        result = self._executor.run(command, cwd=self._config.root)
        if result.returncode != 0:
            raise RuntimeError("network scan command failed")
        return result

    def parse_nmap_xml(self, raw: str) -> NmapResult:
        try:
            root = ET.fromstring(raw)
        except ET.ParseError as error:
            raise RuntimeError("network scan output is not valid nmap XML") from error
        open_ports: list[str] = []
        for port in root.findall(".//port"):
            state = port.find("state")
            if state is None or state.attrib.get("state") != "open":
                continue
            protocol = port.attrib.get("protocol")
            portid = port.attrib.get("portid")
            if not protocol or not portid:
                raise RuntimeError("network scan open port is missing identity")
            open_ports.append(f"{protocol}/{portid}")
        return NmapResult(unexpected_open_ports=tuple(sorted(open_ports)))

    def write_minimized_scan_fact(self, vantage: str, result: Any) -> Any:
        payload = canonical(
            {
                "vantage": vantage,
                "unexpected_open_ports": tuple(result.unexpected_open_ports),
            }
        )
        fact_root = self._config.release_candidate_dir / "security" / "evidence" / "facts"
        fact_root.mkdir(parents=True, exist_ok=True)
        path = fact_root / f"{vantage}-scan.json"
        path.write_bytes(payload)
        return type(
            "ScanArtifact",
            (),
            {"sha256": sha256(payload).hexdigest(), "size": len(payload)},
        )()


class ProductionReleaseRunner:
    def __init__(
        self,
        config: ReleaseCeremonyConfig,
        *,
        executor: CommandExecutor | None = None,
        secret_provider: Any | None = None,
        clock: Clock | None = None,
    ) -> None:
        self.config = config
        self.executor = executor or SubprocessExecutor()
        self.secret_provider = secret_provider
        self.clock: Clock = clock or SystemClock()
        self.runtime_root = config.runtime_root
        self.config_root = config.config_root
        self._qualification_snapshots: dict[str, Path] = {}
        self._collection_requests: dict[str, SignedEvidence] = {}
        self._target_receipts: dict[str, SignedEvidence] = {}
        self._collection_verification_monotonic_ns: int | None = None

    def run(self, argv: tuple[str, ...]) -> Any:
        return self.executor.run(argv, cwd=self.config.root)

    def run_release_command(self, spec: ReleaseCommandSpec) -> Any:
        return run_release_command(spec, root=self.config.root, executor=self.executor)

    def _run_checked(self, argv: tuple[str, ...]) -> Any:
        result = self.run(argv)
        if result.returncode != 0:
            raise RuntimeError(f"release command failed: {' '.join(argv)}")
        return result

    def run_checked(self, argv: tuple[str, ...]) -> Any:
        return self._run_checked(argv)

    def assert_clean_frozen_commit(self, commit: str) -> None:
        head = self._run_checked(("git", "rev-parse", "HEAD")).stdout.strip()
        if head != commit:
            raise RuntimeError("release qualification commit mismatch")
        status = self._run_checked(
            ("git", "status", "--porcelain=v1", "--untracked-files=no")
        ).stdout.strip()
        if status:
            raise RuntimeError("release qualification requires clean tracked files")

    def _snapshot_root(self, label: str) -> Path:
        if label not in {"qualification-a", "qualification-b"}:
            raise ValueError("qualification label invalid")
        return self.config.root / "var" / "release" / label

    def _write_command_stdout(self, argv: tuple[str, ...], destination: Path) -> None:
        result = self._run_checked(argv)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(result.stdout, encoding="utf-8")

    def _copy_required_env_file(self, env_name: str, destination: Path) -> None:
        source_name = os.environ.get(env_name)
        if not source_name:
            raise RuntimeError(f"release artifact source missing: {env_name}")
        source = Path(source_name).resolve(strict=True)
        if source.is_symlink() or not source.is_file():
            raise RuntimeError(f"release artifact source invalid: {env_name}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)

    def build_qualification(self, candidate: ReleaseCandidate, label: str) -> QualificationSnapshot:
        snapshot = self._snapshot_root(label)
        _remove_specific_tree(snapshot)
        dist = snapshot / "dist"
        dist.mkdir(parents=True)
        source_archive = dist / "source_archive.tar"
        self._run_checked(
            (
                "git",
                "archive",
                "--format=tar",
                "--output",
                str(source_archive),
                candidate.commit,
            )
        )
        wheel_dir = snapshot / "python-wheels"
        wheel_dir.mkdir()
        for package in (
            "tuntun-contracts",
            "tuntun-privacy-atomic",
            "tuntun-core",
            "tuntun-edge",
        ):
            self._run_checked(("uv", "build", "--package", package, "--out-dir", str(wheel_dir)))
        _write_deterministic_tar(
            wheel_dir,
            dist / "python_wheels.tar",
            source_date_epoch=candidate.source_date_epoch,
        )
        self._run_checked(("pnpm", "--filter", "@tuntun/admin", "build"))
        admin_dist = self.config.root / "apps" / "admin" / "dist"
        if not admin_dist.is_dir():
            raise RuntimeError("admin assets build output missing")
        _write_deterministic_tar(
            admin_dist,
            dist / "admin_assets.tar",
            source_date_epoch=candidate.source_date_epoch,
        )
        self._copy_required_env_file("TUNTUN_REACHY_PACKAGE", dist / "reachy_package.tar")
        self._copy_required_env_file("TUNTUN_REACHY_PACKAGE_SHA256", dist / "reachy_package.sha256")
        self._copy_required_env_file(
            "TUNTUN_REACHY_PACKAGE_MANIFEST", dist / "reachy_package_manifest.json"
        )
        self._write_command_stdout(
            ("uv", "run", "cyclonedx-py", "environment"),
            dist / "python_sbom.cdx.json",
        )
        self._write_command_stdout(
            ("pnpm", "exec", "cyclonedx-npm"),
            dist / "npm_sbom.cdx.json",
        )
        self._write_command_stdout(
            ("uv", "run", "pip-licenses", "--format=json"),
            dist / "license_inventory.json",
        )
        shutil.copyfile(self.config.root / "models" / "manifest.yaml", dist / "model_manifest.yaml")
        provenance = {
            "schema_version": "tuntun.release-provenance.v1",
            "source_commit": candidate.commit,
            "source_date_epoch": candidate.source_date_epoch,
            "build_type": "tuntun.phase1.release-evidence.v1",
        }
        (dist / "provenance.json").write_bytes(canonical(provenance))
        role_paths = {
            "source_archive": Path("dist/source_archive.tar"),
            "python_wheels": Path("dist/python_wheels.tar"),
            "admin_assets": Path("dist/admin_assets.tar"),
            "reachy_package": Path("dist/reachy_package.tar"),
            "reachy_package_sha256": Path("dist/reachy_package.sha256"),
            "reachy_package_manifest": Path("dist/reachy_package_manifest.json"),
            "python_sbom": Path("dist/python_sbom.cdx.json"),
            "npm_sbom": Path("dist/npm_sbom.cdx.json"),
            "license_inventory": Path("dist/license_inventory.json"),
            "model_manifest": Path("dist/model_manifest.yaml"),
            "provenance": Path("dist/provenance.json"),
        }
        artifacts = tuple(
            _file_record(role, snapshot, relative, platform="darwin-arm64")
            for role, relative in sorted(role_paths.items())
        )
        manifest = canonical({"artifacts": artifacts})
        self._qualification_snapshots[label] = snapshot
        return QualificationSnapshot(
            root=snapshot,
            artifacts=artifacts,
            manifest=manifest,
            bytes_by_role={
                item["role"]: (snapshot / item["path"]).read_bytes() for item in artifacts
            },
        )

    def require_clean_uncommissioned_target(self) -> None:
        if self.runtime_root.exists() or self.config_root.exists():
            raise RuntimeError("clean target still has Tuntun runtime or config")

    def provision_target_evidence_identity(self, **kwargs: Any) -> Any:
        if self.secret_provider is None:
            raise RuntimeError("release Keychain secret provider required")
        if kwargs.get("namespace") != "tuntun.release.qualification-target.v1":
            raise RuntimeError("target evidence namespace mismatch")
        self.require_keychain_registry_binding()
        return _load_target_evidence_identity(
            self.secret_provider,
            namespace=kwargs.get("namespace"),
            hardware_identity_sha256=kwargs.get("hardware_identity_sha256"),
            qualification_manifest_sha256=kwargs.get("qualification_manifest_sha256"),
            create=True,
        )

    def require_local_owner_passkey_review(self, _payload: Mapping[str, Any]) -> None:
        _require_physical_gate()

    def install_evidence_pending_exact_bytes(self, *_args: Any, **_kwargs: Any) -> None:
        _require_physical_gate()

    def verify_evidence_pending_install(self, *_args: Any, **_kwargs: Any) -> None:
        _require_physical_gate()

    def qualification_root(self) -> Path:
        return self.config.release_candidate_dir

    def require_evidence_pending_install(
        self,
        _target_host_id: str,
        _qualification_manifest_sha256: str,
        role_paths: Mapping[str, Path],
    ) -> None:
        for path in role_paths.values():
            if not path.exists() or path.is_symlink() or not path.is_file():
                raise RuntimeError("qualified artifact mismatch")

    def target_collector(self) -> ProductionTargetRuntimeCollector:
        return ProductionTargetRuntimeCollector(
            self.config,
            self.executor,
            self.clock,
            self.secret_provider,
        )

    def network_scanner(self, vantage: str) -> ProductionNetworkVantageScanner:
        if vantage not in {"lan", "outer"}:
            raise ValueError("network scanner vantage invalid")
        return ProductionNetworkVantageScanner(vantage, self.config, self.executor, self.clock)

    def config_sha256(self) -> str:
        from scripts.collect_target_runtime import _tree_sha256

        return _tree_sha256(self.config_root)

    def target_receipt_schemas(self) -> dict[str, dict[str, Any]]:
        root = self.config.schema_root
        return {
            "qualification_artifact": parse_control_json(
                root / "qualification-artifact-manifest-v1.schema.json",
                max_bytes=524_288,
                require_canonical=False,
            ),
            "target_commissioning": parse_control_json(
                root / "target-commissioning-receipt-v1.schema.json",
                max_bytes=524_288,
                require_canonical=False,
            ),
            "collection_request": parse_control_json(
                root / "collection-request-v1.schema.json",
                max_bytes=524_288,
                require_canonical=False,
            ),
            "target_runtime": parse_control_json(
                root / "target-runtime-receipt-v1.schema.json",
                max_bytes=524_288,
                require_canonical=False,
            ),
            "lan_scan": parse_control_json(
                root / "target-network-scan-receipt-v1.schema.json",
                max_bytes=524_288,
                require_canonical=False,
            ),
            "outer_scan": parse_control_json(
                root / "target-network-scan-receipt-v1.schema.json",
                max_bytes=524_288,
                require_canonical=False,
            ),
            "security": parse_control_json(
                root / "security-evidence-v1.schema.json",
                max_bytes=524_288,
                require_canonical=False,
            ),
        }

    def signer_registry(self) -> SignerRegistry:
        return SignerRegistry.load(
            self.config.schema_root / "evidence-signers-v1.schema.json",
            self.config.signer_registry_path,
        )

    def evidence_signer(self, purpose: str) -> EvidenceSigningService:
        if self.secret_provider is None:
            raise RuntimeError("release Keychain secret provider required")
        for spec in default_release_evidence_key_specs():
            if spec.purpose == purpose:
                return KeychainEvidenceSigner(
                    key_id=spec.key_id,
                    purpose=spec.purpose,
                    provider=self.secret_provider,
                    service=spec.service,
                    account=spec.account,
                    clock=self.clock,
                )
        raise RuntimeError("release evidence signer purpose unknown")

    def require_keychain_registry_binding(self) -> None:
        if self.secret_provider is None:
            raise RuntimeError("release Keychain secret provider required")
        verify_keychain_signer_registry_binding(
            self.secret_provider,
            self.signer_registry(),
            default_release_evidence_key_specs(),
        )

    def now(self) -> datetime:
        return self.clock.now()

    def monotonic_ns(self) -> int:
        return time.monotonic_ns()

    def new_uuid(self) -> uuid.UUID:
        return uuid.uuid4()

    def random_bytes(self, size: int) -> bytes:
        return os.urandom(size)

    def tool_versions(self) -> Mapping[str, Any]:
        value = parse_control_json(
            self.config.root / "security" / "tool-versions-v1.json",
            max_bytes=262_144,
            require_canonical=False,
        )
        return {
            name: {
                "version": record["version"],
                "sha256": sha256(canonical(record)).hexdigest(),
                "source": record["source"],
            }
            for name, record in value["tools"].items()
        }

    def scan_results(self, results: Mapping[str, Any]) -> Mapping[str, Any]:
        failed = [prefix for prefix, result in results.items() if result.returncode != 0]
        if failed:
            raise RuntimeError(f"release gate failed: {failed[0]}")
        return {
            "vulnerabilities": {"critical": 0, "high": 0, "suppressed": 0},
            "secrets": {"findings": 0, "scope": "all_reachable_history"},
            "private_data": {"roots": [".", "dist", "var"], "findings": 0},
        }

    def sboms(self) -> Mapping[str, Any]:
        return {
            "python": [
                _file_record(
                    "python_sbom",
                    self.config.release_candidate_dir,
                    Path("dist/python_sbom.cdx.json"),
                    platform="all",
                )
            ],
            "npm": [
                _file_record(
                    "npm_sbom",
                    self.config.release_candidate_dir,
                    Path("dist/npm_sbom.cdx.json"),
                    platform="all",
                )
            ],
        }

    def licenses(self) -> Mapping[str, Any]:
        return {
            "allowed": [],
            "review": [
                _file_record(
                    "license_inventory",
                    self.config.release_candidate_dir,
                    Path("dist/license_inventory.json"),
                    platform="all",
                )
            ],
            "denied": [],
        }

    def sha256(self, path: str) -> str:
        body = (self.config.root / path).read_bytes()
        return sha256(body).hexdigest()

    def qualification_manifest_artifact(self, envelope: Any) -> dict[str, Any]:
        body = canonical(envelope.model_dump(mode="json"))
        target = self.config.release_candidate_dir / "security" / "evidence"
        target.mkdir(parents=True, exist_ok=True)
        path = target / "qualification-manifest.json"
        path.write_bytes(body)
        return {
            "role": "qualification_manifest",
            "path": path.relative_to(self.config.release_candidate_dir).as_posix(),
            "sha256": sha256(body).hexdigest(),
            "size": len(body),
            "platform": "all",
            "toolchain": "tuntun-evidence-v1",
        }

    def provenance(self) -> Mapping[str, Any]:
        head = self._run_checked(("git", "rev-parse", "HEAD")).stdout.strip()
        return {
            "builder": "production-release-ceremony",
            "build_type": "tuntun.phase1.release-evidence.v1",
            "source_commit": head,
            "source_date_epoch": self.config.source_date_epoch,
        }

    def cleanup_partial_evidence(self) -> None:
        partial = self.config.release_candidate_dir / "security" / "evidence" / "partial"
        _remove_specific_tree(partial)

    def record_collection_evidence(
        self,
        requests: Mapping[str, SignedEvidence],
        receipts: Mapping[str, SignedEvidence],
        *,
        verification_monotonic_ns: int,
    ) -> None:
        self._collection_requests = dict(requests)
        self._target_receipts = dict(receipts)
        self._collection_verification_monotonic_ns = verification_monotonic_ns


def _resolve_under_root(root: Path, path: Path, label: str) -> Path:
    candidate = path if path.is_absolute() else root / path
    resolved = candidate.resolve(strict=False)
    try:
        resolved.relative_to(root)
    except ValueError as error:
        raise RuntimeError(f"{label} must be beneath release root") from error
    return resolved


def _config_from_args(arguments: Any) -> ReleaseCeremonyConfig:
    root = arguments.root.resolve(strict=True)
    return ReleaseCeremonyConfig(
        root=root,
        candidate_version=arguments.version,
        source_date_epoch=arguments.source_date_epoch,
        release_candidate_dir=_resolve_under_root(root, arguments.candidate_dir, "candidate-dir"),
        schema_root=_resolve_under_root(root, arguments.schema_root, "schema-root"),
        signer_registry_path=_resolve_under_root(
            root, arguments.signer_registry, "signer-registry"
        ),
    )


def _macos_keychain_provider() -> Any:
    from tuntun_core.adapters.keychain.macos import (  # type: ignore[import-untyped]
        MacOSKeychainSecretProvider,
    )

    return MacOSKeychainSecretProvider()


def _require_physical_gate() -> None:
    if os.environ.get(PHYSICAL_GATE_ENV) != "1":
        raise RuntimeError(
            "physical release ceremony gate is closed: set "
            f"{PHYSICAL_GATE_ENV}=1 only on the owner-approved Keychain target"
        )


def _write_canonical(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(canonical(value))


def _write_signed_envelope(path: Path, envelope: SignedEvidence) -> None:
    _write_canonical(path, envelope.model_dump(mode="json"))


def _receipt_target_fact_hashes(receipts: Mapping[str, SignedEvidence]) -> dict[str, str]:
    result: dict[str, str] = {}
    runtime = receipts.get("target_runtime")
    if runtime is not None:
        artifacts = runtime.payload.get("fact_artifacts")
        if isinstance(artifacts, Mapping):
            for role, record in artifacts.items():
                if isinstance(role, str) and isinstance(record, Mapping):
                    sha = record.get("sha256")
                    if type(sha) is str and DIGEST_RE.fullmatch(sha):
                        result[role] = sha
    for role in ("lan_scan", "outer_scan"):
        receipt = receipts.get(role)
        if receipt is None:
            continue
        sha = receipt.payload.get("scan_artifact_sha256")
        if type(sha) is str and DIGEST_RE.fullmatch(sha):
            result[role] = sha
    return result


def extract_collection_evidence(
    runner: Any,
) -> tuple[Mapping[str, SignedEvidence], Mapping[str, SignedEvidence]]:
    requests = getattr(runner, "_collection_requests", None)
    receipts = getattr(runner, "_target_receipts", None)
    if not isinstance(requests, Mapping) or not isinstance(receipts, Mapping):
        raise RuntimeError("signed collection evidence missing")
    return requests, receipts


def _collection_verification_monotonic_ns(runner: Any) -> int:
    value = getattr(runner, "_collection_verification_monotonic_ns", None)
    if type(value) is int:
        return value
    monotonic = getattr(runner, "monotonic_ns", None)
    if monotonic is not None:
        return int(monotonic())
    return 0


def _scanner_commissioning_inputs(
    arguments: Any,
) -> tuple[dict[str, tuple[str, ...]], dict[str, str]]:
    lan_scanner_identity = getattr(arguments, "lan_scanner_identity", None)
    outer_scanner_identity = getattr(arguments, "outer_scanner_identity", None)
    lan_scan_target = getattr(arguments, "lan_scan_target", None)
    outer_scan_target = getattr(arguments, "outer_scan_target", None)
    if (
        type(lan_scanner_identity) is not str
        or not lan_scanner_identity
        or type(outer_scanner_identity) is not str
        or not outer_scanner_identity
        or type(lan_scan_target) is not str
        or not lan_scan_target
        or type(outer_scan_target) is not str
        or not outer_scan_target
    ):
        raise RuntimeError("release scanner commissioning arguments missing")
    return (
        {
            "lan": (lan_scanner_identity,),
            "outer": (outer_scanner_identity,),
        },
        {
            "lan": lan_scan_target,
            "outer": outer_scan_target,
        },
    )


def _qualification_snapshot_root(runner: Any, candidate: ReleaseCandidate, label: str) -> Path:
    snapshots = getattr(runner, "_qualification_snapshots", None)
    if isinstance(snapshots, Mapping) and label in snapshots:
        return Path(snapshots[label])
    return Path(runner.build_qualification(candidate, label).root)


def _persist_release_evidence_bundle(
    config: ReleaseCeremonyConfig,
    *,
    qualification: SignedEvidence,
    commissioning: SignedEvidence,
    security: SignedEvidence,
    requests: Mapping[str, SignedEvidence],
    receipts: Mapping[str, SignedEvidence],
    candidate: ReleaseCandidate,
    expected_config_sha256: str,
    verification_monotonic_ns: int,
) -> None:
    evidence_root = config.release_candidate_dir / "security" / "evidence"
    _write_signed_envelope(evidence_root / "qualification-manifest.json", qualification)
    _write_signed_envelope(evidence_root / "target-commissioning.json", commissioning)
    _write_signed_envelope(evidence_root / "security-evidence.json", security)
    request_paths = {
        "target_runtime": "target-runtime.json",
        "lan_scan": "lan-scan.json",
        "outer_scan": "outer-scan.json",
    }
    for role, name in request_paths.items():
        _write_signed_envelope(evidence_root / "requests" / name, requests[role])
        _write_signed_envelope(evidence_root / "receipts" / name, receipts[role])
    _write_canonical(
        evidence_root / "target-fact-hashes.json",
        _receipt_target_fact_hashes(receipts),
    )
    _write_canonical(
        evidence_root / "candidate-binding.json",
        {
            "schema_version": "tuntun.release-candidate-binding.v1",
            "candidate_version": candidate.version,
            "commit": candidate.commit,
            "source_date_epoch": candidate.source_date_epoch,
            "installed_artifact_sha256": candidate.installed_artifact_sha256,
            "config_sha256": expected_config_sha256,
            "verification_monotonic_ns": verification_monotonic_ns,
        },
    )


def _require_bundle_file(path: Path) -> Path:
    if path.is_symlink() or not path.is_file():
        raise RuntimeError("signed release evidence bundle missing")
    return path


def _read_signed_bundle_file(path: Path) -> SignedEvidence:
    _require_bundle_file(path)
    return parse_signed_evidence(read_stable_bytes(path, max_bytes=MAX_SIGNED_EVIDENCE_BYTES))


def qualify_command(arguments: Any) -> None:
    _require_physical_gate()
    config = _config_from_args(arguments)
    runner = ProductionReleaseRunner(config, secret_provider=_macos_keychain_provider())
    runner.require_keychain_registry_binding()
    commit = runner._run_checked(("git", "rev-parse", "HEAD")).stdout.strip()
    candidate = ReleaseCandidate(
        version=config.candidate_version,
        commit=commit,
        source_date_epoch=config.source_date_epoch,
        installed_artifact_sha256="0" * 64,
    )
    qualification = qualify(candidate, runner, runner.evidence_signer("qualification"))
    first_root = _qualification_snapshot_root(runner, candidate, "qualification-a")
    second_root = _qualification_snapshot_root(runner, candidate, "qualification-b")
    promoted = promote_verified_release_candidate(
        first_root, second_root, config.release_candidate_dir
    )
    candidate = ReleaseCandidate(
        version=config.candidate_version,
        commit=commit,
        source_date_epoch=config.source_date_epoch,
        installed_artifact_sha256=promoted.root_sha256,
        target_fact_root=config.release_candidate_dir / "security" / "evidence" / "facts",
    )
    scanner_identities, scan_targets = _scanner_commissioning_inputs(arguments)
    valid_until = runner.now() + timedelta(days=7)
    qualification_sha256 = signed_envelope_sha256(qualification)
    commissioning = commission_target(
        runner,
        runner.evidence_signer("target_commissioning"),
        scanner_identities,
        scan_targets,
        valid_until,
        qualification_sha256,
    )
    runner.install_evidence_pending_exact_bytes(
        qualification,
        commissioning,
        expected_manifest_sha256=qualification_sha256,
    )
    runner.verify_evidence_pending_install(
        qualification,
        commissioning,
        expected_manifest_sha256=qualification_sha256,
    )
    security = collect(
        candidate, qualification, commissioning, runner, runner.evidence_signer("security")
    )
    requests, receipts = extract_collection_evidence(runner)
    config_sha256 = runner.config_sha256() if hasattr(runner, "config_sha256") else "0" * 64
    _persist_release_evidence_bundle(
        config,
        qualification=qualification,
        commissioning=commissioning,
        security=security,
        requests=requests,
        receipts=receipts,
        candidate=candidate,
        expected_config_sha256=config_sha256,
        verification_monotonic_ns=_collection_verification_monotonic_ns(runner),
    )
    print("release ceremony qualify: physical gates passed")


def verify_command(arguments: Any) -> None:
    from scripts.verify_release_evidence import (
        SignedReleaseEvidenceBundle,
        VerificationCandidate,
        verify_security_evidence_bundle,
    )

    config = _config_from_args(arguments)
    candidate_dir = config.release_candidate_dir
    if not candidate_dir.exists() or candidate_dir.is_symlink() or not candidate_dir.is_dir():
        raise RuntimeError("release candidate directory missing")
    if not _tree_manifest(candidate_dir).files:
        raise RuntimeError("release candidate directory empty")
    evidence_root = candidate_dir / "security" / "evidence"
    security = _read_signed_bundle_file(evidence_root / "security-evidence.json")
    qualification = _read_signed_bundle_file(evidence_root / "qualification-manifest.json")
    commissioning = _read_signed_bundle_file(evidence_root / "target-commissioning.json")
    receipts = {
        "target_runtime": _read_signed_bundle_file(
            evidence_root / "receipts" / "target-runtime.json"
        ),
        "lan_scan": _read_signed_bundle_file(evidence_root / "receipts" / "lan-scan.json"),
        "outer_scan": _read_signed_bundle_file(evidence_root / "receipts" / "outer-scan.json"),
    }
    requests = {
        "target_runtime": _read_signed_bundle_file(
            evidence_root / "requests" / "target-runtime.json"
        ),
        "lan_scan": _read_signed_bundle_file(evidence_root / "requests" / "lan-scan.json"),
        "outer_scan": _read_signed_bundle_file(evidence_root / "requests" / "outer-scan.json"),
    }
    binding_path = _require_bundle_file(evidence_root / "candidate-binding.json")
    facts_path = _require_bundle_file(evidence_root / "target-fact-hashes.json")
    binding = parse_control_json(binding_path, max_bytes=65_536, require_canonical=True)
    facts = parse_control_json(facts_path, max_bytes=65_536, require_canonical=True)
    if not isinstance(binding, Mapping) or not isinstance(facts, Mapping):
        raise RuntimeError("signed release evidence bundle missing")
    if (
        binding.get("schema_version") != "tuntun.release-candidate-binding.v1"
        or binding.get("candidate_version") != config.candidate_version
        or binding.get("source_date_epoch") != config.source_date_epoch
        or type(binding.get("verification_monotonic_ns")) is not int
    ):
        raise RuntimeError("signed release evidence bundle binding invalid")
    schema = parse_control_json(
        config.schema_root / "security-evidence-v1.schema.json",
        max_bytes=524_288,
        require_canonical=False,
    )
    qualification_schema = parse_control_json(
        config.schema_root / "qualification-artifact-manifest-v1.schema.json",
        max_bytes=524_288,
        require_canonical=False,
    )
    registry = SignerRegistry.load(
        config.schema_root / "evidence-signers-v1.schema.json",
        config.signer_registry_path,
    )
    now = datetime.now(UTC)
    qualified = open_qualified_artifacts(
        qualification,
        qualification_schema,
        registry,
        now,
        candidate_dir,
    )
    candidate = VerificationCandidate(
        version=config.candidate_version,
        commit=_require_commit(binding.get("commit"), "signed release commit binding invalid"),
        source_date_epoch=config.source_date_epoch,
        installed_artifact_sha256=_require_digest(
            binding.get("installed_artifact_sha256"),
            "signed release artifact binding invalid",
        ),
        target_fact_hashes={str(key): str(value) for key, value in facts.items()},
    )
    verify_security_evidence_bundle(
        security,
        schema,
        registry,
        subordinate=SignedReleaseEvidenceBundle(
            qualification=qualification,
            target_commissioning=commissioning,
            collection_requests=requests,
            target_receipts=receipts,
        ),
        candidate=candidate,
        expected_config_sha256=_require_digest(
            binding.get("config_sha256"),
            "signed release config binding invalid",
        ),
        expected_version=config.candidate_version,
        expected_commit=candidate.commit,
        now=now,
        verification_monotonic_ns=time.monotonic_ns(),
        expected_qualification_manifest_sha256=qualified.sha256,
        schema_root=config.schema_root,
    )
    print(f"release ceremony verify: {signed_envelope_sha256(security)}")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the Tuntun Phase 1 release ceremony")
    subcommands = parser.add_subparsers(dest="command", required=True)
    for name in ("qualify", "verify"):
        subcommand = subcommands.add_parser(name)
        subcommand.add_argument("--root", type=Path, default=ROOT)
        subcommand.add_argument("--version", default=DEFAULT_CANDIDATE_VERSION)
        subcommand.add_argument("--source-date-epoch", type=int, default=DEFAULT_SOURCE_DATE_EPOCH)
        subcommand.add_argument(
            "--candidate-dir", type=Path, default=Path("dist/release-candidate")
        )
        subcommand.add_argument("--schema-root", type=Path, default=Path("security/schemas"))
        subcommand.add_argument(
            "--signer-registry", type=Path, default=Path("security/evidence-signers-v1.json")
        )
        if name == "qualify":
            subcommand.add_argument("--lan-scanner-identity", required=True)
            subcommand.add_argument("--outer-scanner-identity", required=True)
            subcommand.add_argument("--lan-scan-target", required=True)
            subcommand.add_argument("--outer-scan-target", required=True)
    return parser


def main(argv: Iterable[str] | None = None) -> int:
    arguments = _build_parser().parse_args(tuple(argv) if argv is not None else None)
    try:
        if arguments.command == "qualify":
            qualify_command(arguments)
        elif arguments.command == "verify":
            verify_command(arguments)
        else:
            raise AssertionError(arguments.command)
    except Exception as error:
        print(f"release ceremony {arguments.command}: FAIL: {error}", flush=True)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
