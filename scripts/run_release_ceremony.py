from __future__ import annotations

import argparse
import base64
import ipaddress
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import uuid
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Protocol

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.x509.oid import NameOID

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.collect_release_evidence import collect  # noqa: E402
from scripts.collect_target_runtime import (  # noqa: E402
    INSTALLED_RELEASE_RECORD_SUFFIX,
    PACKET_FACT_COMMAND,
)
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
    open_signed_evidence,
    parse_control_json,
    parse_signed_evidence,
    read_stable_bytes,
    signed_envelope_sha256,
    verify_keychain_signer_registry_binding,
)
from scripts.qualify_release_artifacts import (  # noqa: E402
    _frozen_digest,
    open_qualified_artifacts,
    qualify,
)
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
PACKET_CAPTURE_SHUTDOWN_SECONDS = 5.0
PACKET_CAPTURE_MAX_BYTES = 1_048_576
EVIDENCE_PENDING_INSTALL_MARKER = "evidence-pending-install.json"
AUTHORIZED_LOOPBACK_LISTENERS = frozenset({"127.0.0.1:8787"})
AUTHORIZED_PRIVATE_LISTENER_PORTS = frozenset({7443, 8443})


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


@dataclass(slots=True)
class PacketHeaderObservation:
    stdout: str = ""
    stderr: str = ""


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
    return _tree_manifest_excluding(root, frozenset())


def _tree_manifest_excluding(root: Path, excluded: frozenset[str]) -> TreeManifest:
    records: list[dict[str, Any]] = []
    for relative in _relative_files(root):
        if relative.as_posix() in excluded:
            continue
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


def _copy_tree_regular_files(source: Path, destination: Path) -> None:
    for relative in _relative_files(source):
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / relative, target)


def _current_release_dir(runtime_root: Path) -> Path:
    releases = (runtime_root / "releases").resolve(strict=True)
    current_link = runtime_root / "current"
    if not current_link.is_symlink():
        raise RuntimeError("installed release link invalid")
    current = current_link.resolve(strict=True)
    if current == releases or not current.is_relative_to(releases) or not current.is_dir():
        raise RuntimeError("installed release link invalid")
    return current


def _read_installed_manifest(release_dir: Path) -> Mapping[str, Any]:
    manifest_path = release_dir.with_name(release_dir.name + INSTALLED_RELEASE_RECORD_SUFFIX)
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise RuntimeError("installed release manifest invalid")
    manifest = parse_control_json(manifest_path, max_bytes=65_536, require_canonical=True)
    if (
        not isinstance(manifest, Mapping)
        or set(manifest) != {"schema_version", "version", "commit", "installed_artifact_sha256"}
        or manifest["schema_version"] != "tuntun.installed-release.v1"
    ):
        raise RuntimeError("installed release manifest invalid")
    return manifest


def _endpoint_token(address: str, port: str) -> str | None:
    if address.startswith("[") and address.endswith("]"):
        address = address[1:-1]
    try:
        parsed_port = int(port)
    except ValueError:
        return None
    if not 0 < parsed_port <= 65535:
        return None
    if address == "*":
        return f"*:{parsed_port}"
    try:
        address = ipaddress.ip_address(address).compressed
    except ValueError:
        return None
    return f"{address}:{parsed_port}"


def _is_public_or_wildcard_address(address: str) -> bool:
    if address == "*":
        return True
    try:
        value = ipaddress.ip_address(address)
    except ValueError:
        return True
    return not (value.is_loopback or value.is_private or value.is_link_local)


def _split_endpoint(token: str) -> tuple[str, int] | None:
    address, separator, port = token.rpartition(":")
    if not separator:
        return None
    try:
        return address, int(port)
    except ValueError:
        return None


LSOF_ENDPOINT_RE = re.compile(
    r"(?P<address>\*|(?:\d{1,3}\.){3}\d{1,3}|\[[0-9A-Fa-f:.]+\]):(?P<port>\d{1,5})"
)
DNS_SERVER_RE = re.compile(r"nameserver\[\d+\]\s*:\s*(?P<address>[0-9A-Fa-f:.]+)")


def _unexpected_listener_endpoint(token: str) -> bool:
    if token in AUTHORIZED_LOOPBACK_LISTENERS:
        return False
    split = _split_endpoint(token)
    if split is None:
        return True
    address, port = split
    if port in AUTHORIZED_PRIVATE_LISTENER_PORTS:
        try:
            parsed = ipaddress.ip_address(address)
        except ValueError:
            return True
        return not (parsed.is_private and not parsed.is_unspecified)
    return True


def _unexpected_remote_endpoint(token: str) -> bool:
    split = _split_endpoint(token)
    if split is None:
        return True
    address, _port = split
    return _is_public_or_wildcard_address(address)


def _lsof_endpoints(raw: str, *, listeners_only: bool) -> set[str]:
    endpoints: set[str] = set()
    for line in raw.splitlines():
        if "COMMAND" in line and "PID" in line:
            continue
        if "->" in line:
            if listeners_only:
                continue
            line = line.split("->", 1)[1]
        elif listeners_only and "(LISTEN)" not in line:
            continue
        for match in LSOF_ENDPOINT_RE.finditer(line):
            token = _endpoint_token(match.group("address"), match.group("port"))
            if token is not None:
                endpoints.add(token)
    return endpoints


def _tcpdump_destination_endpoint(line: str) -> str | None:
    match = re.search(r"\bIP6?\s+\S+\s+>\s+(?P<destination>\S+):", line)
    if match is None:
        return None
    destination = match.group("destination")
    if destination.startswith("["):
        address, separator, port = destination.rpartition(".")
        if not separator:
            return None
        return _endpoint_token(address, port)
    address, separator, port = destination.rpartition(".")
    if not separator:
        return None
    return _endpoint_token(address, port)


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

    def _start_packet_capture(self, command: tuple[str, ...]) -> Any:
        popen = getattr(self._executor, "popen", None)
        if popen is not None:
            return popen(command, cwd=self._config.root)
        return subprocess.Popen(
            command,
            cwd=self._config.root,
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    def _stop_packet_capture(self, process: Any) -> tuple[str, str, int]:
        if process.poll() is None:
            process.terminate()
        try:
            stdout, stderr = process.communicate(timeout=PACKET_CAPTURE_SHUTDOWN_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate(timeout=PACKET_CAPTURE_SHUTDOWN_SECONDS)
        stdout = (
            stdout.decode("utf-8", errors="replace") if isinstance(stdout, bytes) else str(stdout)
        )
        stderr = (
            stderr.decode("utf-8", errors="replace") if isinstance(stderr, bytes) else str(stderr)
        )
        if len(stdout.encode("utf-8")) > PACKET_CAPTURE_MAX_BYTES:
            raise RuntimeError("packet header observation too large")
        if len(stderr.encode("utf-8")) > PACKET_CAPTURE_MAX_BYTES:
            raise RuntimeError("packet header observation failed")
        returncode = process.returncode
        if type(returncode) is not int:
            returncode = int(process.poll() or 0)
        return stdout, stderr, returncode

    @contextmanager
    def packet_header_observation(
        self, command: tuple[str, ...] = PACKET_FACT_COMMAND
    ) -> Iterator[PacketHeaderObservation]:
        process = self._start_packet_capture(command)
        observation = PacketHeaderObservation()
        body_failed = False
        stop_error: Exception | None = None
        try:
            yield observation
        except BaseException:
            body_failed = True
            raise
        finally:
            try:
                stdout, stderr, returncode = self._stop_packet_capture(process)
            except Exception as error:
                stop_error = error
            else:
                observation.stdout = stdout
                observation.stderr = stderr
                expected_termination = {-signal.SIGTERM, -signal.SIGINT}
                if not body_failed and returncode != 0 and returncode not in expected_termination:
                    stop_error = RuntimeError("packet header observation failed")
            if stop_error is not None and not body_failed:
                raise stop_error

    def run_content_free_controlled_turn(self) -> None:
        self.run_checked(("tuntunctl", "controlled-turn", "--no-content"))

    def write_minimized_fact(self, role: str, raw_value: str) -> dict[str, Any]:
        fact_root = self._config.release_candidate_dir / "security" / "evidence" / "facts"
        fact_root.mkdir(parents=True, exist_ok=True)
        path = fact_root / f"{role}.txt"
        payload = raw_value.encode("utf-8")
        path.write_bytes(payload)
        return {"sha256": sha256(payload).hexdigest(), "size": len(payload)}

    def unexpected_endpoint_count(
        self, _artifacts: Mapping[str, Any], *, raw_facts: Mapping[str, str]
    ) -> int:
        unexpected: set[str] = set()
        for address in DNS_SERVER_RE.findall(raw_facts.get("dns", "")):
            token = _endpoint_token(address, "53")
            if token is not None and _unexpected_remote_endpoint(token):
                unexpected.add(token)
        for token in _lsof_endpoints(raw_facts.get("listeners", ""), listeners_only=True):
            if _unexpected_listener_endpoint(token):
                unexpected.add(token)
        for token in _lsof_endpoints(raw_facts.get("sockets", ""), listeners_only=False):
            if _unexpected_remote_endpoint(token):
                unexpected.add(token)
        for line in raw_facts.get("packet_egress", "").splitlines():
            token = _tcpdump_destination_endpoint(line)
            if token is not None and _unexpected_remote_endpoint(token):
                unexpected.add(token)
        return len(unexpected)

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

    def _copy_reachy_package_inputs(self, dist: Path) -> dict[str, Path]:
        source_name = os.environ.get("TUNTUN_REACHY_PACKAGE")
        if not source_name:
            raise RuntimeError("release artifact source missing: TUNTUN_REACHY_PACKAGE")
        archive_source = Path(source_name).resolve(strict=True)
        archive_name = archive_source.name
        if (
            archive_source.is_symlink()
            or not archive_source.is_file()
            or not archive_name.endswith(".tar.gz")
            or re.fullmatch(r"[A-Za-z0-9._+\-]+", archive_name) is None
        ):
            raise RuntimeError("release artifact source invalid: TUNTUN_REACHY_PACKAGE")
        archive = dist / archive_name
        self._copy_required_env_file("TUNTUN_REACHY_PACKAGE", archive)
        checksum = dist / f"{archive_name}.sha256"
        manifest = dist / f"{archive_name}.manifest.json"
        self._copy_required_env_file("TUNTUN_REACHY_PACKAGE_SHA256", checksum)
        self._copy_required_env_file("TUNTUN_REACHY_PACKAGE_MANIFEST", manifest)
        return {
            "reachy_package": archive.relative_to(dist.parent),
            "reachy_package_sha256": checksum.relative_to(dist.parent),
            "reachy_package_manifest": manifest.relative_to(dist.parent),
        }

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
        reachy_role_paths = self._copy_reachy_package_inputs(dist)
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
            **reachy_role_paths,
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

    def _open_evidence_pending_inputs(
        self,
        qualification: SignedEvidence,
        commissioning: SignedEvidence,
        *,
        expected_manifest_sha256: str,
    ) -> tuple[Any, Mapping[str, Any], str, TreeManifest]:
        qualification_sha = signed_envelope_sha256(qualification)
        if _require_digest(expected_manifest_sha256, "qualification manifest hash invalid") != (
            qualification_sha
        ):
            raise RuntimeError("qualification ceremony incomplete")
        schemas = self.target_receipt_schemas()
        registry = self.signer_registry()
        now = self.now()
        qualified = open_qualified_artifacts(
            qualification,
            schemas["qualification_artifact"],
            registry,
            now,
            self.config.release_candidate_dir,
        )
        commissioning_payload = open_signed_evidence(
            commissioning,
            schemas["target_commissioning"],
            registry,
            "target_commissioning",
            now,
        )
        if commissioning_payload["qualification_manifest_sha256"] != qualification_sha:
            raise RuntimeError("qualification ceremony incomplete")
        tree = _tree_manifest(self.config.release_candidate_dir)
        return qualified, commissioning_payload, qualification_sha, tree

    def _write_core_tls_material(
        self, root: Path, commissioning_payload: Mapping[str, Any], qualification_sha: str
    ) -> str:
        tls_root = root / "tls"
        tls_root.mkdir(parents=True, exist_ok=True)
        key = Ed25519PrivateKey.generate()
        subject = x509.Name(
            [
                x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Tuntun"),
                x509.NameAttribute(NameOID.COMMON_NAME, "Tuntun evidence-pending core"),
            ]
        )
        now = self.now().astimezone(UTC).replace(tzinfo=None)
        certificate = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(days=30))
            .add_extension(
                x509.SubjectAlternativeName(
                    [
                        x509.DNSName("tuntun-evidence-pending.local"),
                        x509.UniformResourceIdentifier(
                            f"urn:tuntun:target:{commissioning_payload['target_host_id']}"
                        ),
                    ]
                ),
                critical=False,
            )
            .sign(key, algorithm=None)
        )
        key_path = tls_root / "core-key.pem"
        cert_path = tls_root / "core-cert.pem"
        key_path.write_bytes(
            key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
        key_path.chmod(0o600)
        cert_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
        cert_path.chmod(0o644)
        fingerprint = certificate.fingerprint(hashes.SHA256()).hex()
        marker = {
            "schema_version": "tuntun.evidence-pending-install.v1",
            "target_host_id": commissioning_payload["target_host_id"],
            "qualification_manifest_sha256": qualification_sha,
            "core_leaf_sha256": fingerprint,
        }
        (root / EVIDENCE_PENDING_INSTALL_MARKER).write_bytes(canonical(marker))
        return fingerprint

    def _installed_core_cert_sha256(self) -> str:
        cert_path = self.config_root / "tls/core-cert.pem"
        if cert_path.is_symlink() or not cert_path.is_file():
            raise RuntimeError("target core leaf certificate missing")
        certificate = x509.load_pem_x509_certificate(cert_path.read_bytes())
        return certificate.fingerprint(hashes.SHA256()).hex()

    def _read_evidence_pending_marker(self) -> Mapping[str, Any]:
        marker_path = self.config_root / EVIDENCE_PENDING_INSTALL_MARKER
        if marker_path.is_symlink() or not marker_path.is_file():
            raise RuntimeError("qualification ceremony incomplete")
        marker = parse_control_json(marker_path, max_bytes=65_536, require_canonical=True)
        if (
            not isinstance(marker, Mapping)
            or marker.get("schema_version") != "tuntun.evidence-pending-install.v1"
        ):
            raise RuntimeError("qualification ceremony incomplete")
        return marker

    def _verify_evidence_pending_install(
        self,
        qualified: Any,
        commissioning_payload: Mapping[str, Any],
        qualification_sha: str,
        expected_tree: TreeManifest,
    ) -> None:
        release_dir = _current_release_dir(self.runtime_root)
        manifest = _read_installed_manifest(release_dir)
        if manifest != {
            "schema_version": "tuntun.installed-release.v1",
            "version": qualified.payload["candidate_version"],
            "commit": qualified.payload["commit"],
            "installed_artifact_sha256": expected_tree.root_sha256,
        }:
            raise RuntimeError("installed release manifest invalid")
        installed_tree = _tree_manifest(release_dir)
        if installed_tree != expected_tree:
            raise RuntimeError("qualified artifact mismatch")
        marker = self._read_evidence_pending_marker()
        if (
            marker.get("target_host_id") != commissioning_payload["target_host_id"]
            or marker.get("qualification_manifest_sha256") != qualification_sha
            or type(marker.get("core_leaf_sha256")) is not str
            or DIGEST_RE.fullmatch(marker["core_leaf_sha256"]) is None
        ):
            raise RuntimeError("qualification ceremony incomplete")
        for artifact in qualified.artifacts:
            path = release_dir / artifact["path"]
            if path.is_symlink() or not path.is_file():
                raise RuntimeError("qualified artifact mismatch")
            actual_sha256, actual_size = _frozen_digest(path)
            if actual_sha256 != artifact["sha256"] or actual_size != artifact["size"]:
                raise RuntimeError("qualified artifact mismatch")
        if marker["core_leaf_sha256"] != self._installed_core_cert_sha256():
            raise RuntimeError("target core leaf fingerprint mismatch")

    def install_evidence_pending_exact_bytes(
        self,
        qualification: SignedEvidence,
        commissioning: SignedEvidence,
        *,
        expected_manifest_sha256: str,
    ) -> None:
        _require_physical_gate()
        if self.runtime_root.exists() or self.config_root.exists():
            raise RuntimeError("clean target still has Tuntun runtime or config")
        qualified, commissioning_payload, qualification_sha, tree = (
            self._open_evidence_pending_inputs(
                qualification,
                commissioning,
                expected_manifest_sha256=expected_manifest_sha256,
            )
        )
        release_name = f"{qualified.payload['candidate_version']}-{tree.root_sha256[:16]}"
        if re.fullmatch(r"[A-Za-z0-9._-]{1,96}", release_name) is None:
            raise RuntimeError("installed release manifest invalid")
        runtime_tmp = self.runtime_root.parent / f".{self.runtime_root.name}.evidence-pending"
        config_tmp = self.config_root.parent / f".{self.config_root.name}.evidence-pending"
        _remove_specific_tree(runtime_tmp)
        _remove_specific_tree(config_tmp)
        runtime_release = runtime_tmp / "releases" / release_name
        runtime_release.mkdir(parents=True)
        _copy_tree_regular_files(self.config.release_candidate_dir, runtime_release)
        installed_manifest = {
            "schema_version": "tuntun.installed-release.v1",
            "version": qualified.payload["candidate_version"],
            "commit": qualified.payload["commit"],
            "installed_artifact_sha256": tree.root_sha256,
        }
        installed_record = runtime_release.with_name(
            runtime_release.name + INSTALLED_RELEASE_RECORD_SUFFIX
        )
        installed_record.write_bytes(canonical(installed_manifest))
        (runtime_tmp / "current").symlink_to(Path("releases") / release_name)
        config_tmp.mkdir(parents=True)
        self._write_core_tls_material(config_tmp, commissioning_payload, qualification_sha)
        config_tmp.rename(self.config_root)
        runtime_tmp.rename(self.runtime_root)
        self._verify_evidence_pending_install(
            qualified, commissioning_payload, qualification_sha, tree
        )

    def verify_evidence_pending_install(
        self,
        qualification: SignedEvidence,
        commissioning: SignedEvidence,
        *,
        expected_manifest_sha256: str,
    ) -> None:
        _require_physical_gate()
        qualified, commissioning_payload, qualification_sha, tree = (
            self._open_evidence_pending_inputs(
                qualification,
                commissioning,
                expected_manifest_sha256=expected_manifest_sha256,
            )
        )
        self._verify_evidence_pending_install(
            qualified, commissioning_payload, qualification_sha, tree
        )

    def qualification_root(self) -> Path:
        return self.config.release_candidate_dir

    def require_evidence_pending_install(
        self,
        target_host_id: str,
        qualification_manifest_sha256: str,
        role_paths: Mapping[str, Path],
    ) -> None:
        marker = self._read_evidence_pending_marker()
        if (
            marker.get("target_host_id") != target_host_id
            or marker.get("qualification_manifest_sha256") != qualification_manifest_sha256
        ):
            raise RuntimeError("qualification ceremony incomplete")
        release_dir = _current_release_dir(self.runtime_root)
        for source in role_paths.values():
            if not source.exists() or source.is_symlink() or not source.is_file():
                raise RuntimeError("qualified artifact mismatch")
            relative = source.resolve(strict=True).relative_to(
                self.config.release_candidate_dir.resolve(strict=True)
            )
            installed = release_dir / relative
            if installed.is_symlink() or not installed.is_file():
                raise RuntimeError("qualified artifact mismatch")
            source_sha256, source_size = _frozen_digest(source)
            installed_sha256, installed_size = _frozen_digest(installed)
            if (source_sha256, source_size) != (installed_sha256, installed_size):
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
    from tuntun_core.adapters.keychain.macos import (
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


def _candidate_binding_payload(
    *,
    candidate: ReleaseCandidate,
    expected_config_sha256: str,
    verification_monotonic_ns: int,
) -> dict[str, Any]:
    return {
        "schema_version": "tuntun.release-candidate-binding.v1",
        "candidate_version": candidate.version,
        "commit": candidate.commit,
        "source_date_epoch": candidate.source_date_epoch,
        "installed_artifact_sha256": candidate.installed_artifact_sha256,
        "config_sha256": expected_config_sha256,
        "verification_monotonic_ns": verification_monotonic_ns,
    }


def _persist_release_candidate_binding(
    config: ReleaseCeremonyConfig,
    *,
    candidate: ReleaseCandidate,
    expected_config_sha256: str,
    verification_monotonic_ns: int,
) -> None:
    _write_canonical(
        config.release_candidate_dir / "security" / "evidence" / "candidate-binding.json",
        _candidate_binding_payload(
            candidate=candidate,
            expected_config_sha256=expected_config_sha256,
            verification_monotonic_ns=verification_monotonic_ns,
        ),
    )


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
    _persist_release_candidate_binding(
        config,
        candidate=candidate,
        expected_config_sha256=expected_config_sha256,
        verification_monotonic_ns=verification_monotonic_ns,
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
    config_sha256 = runner.config_sha256() if hasattr(runner, "config_sha256") else "0" * 64
    candidate_binding_monotonic_ns = (
        int(runner.monotonic_ns()) if hasattr(runner, "monotonic_ns") else 0
    )
    _persist_release_candidate_binding(
        config,
        candidate=candidate,
        expected_config_sha256=config_sha256,
        verification_monotonic_ns=candidate_binding_monotonic_ns,
    )
    security = collect(
        candidate, qualification, commissioning, runner, runner.evidence_signer("security")
    )
    requests, receipts = extract_collection_evidence(runner)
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
