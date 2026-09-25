from __future__ import annotations

import base64
import dataclasses
import shutil
import uuid
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import scripts.evidence as evidence
from scripts.collect_release_evidence import CollectionBracket

ROOT = Path(__file__).parents[2]
SCHEMA_ROOT = ROOT / "security" / "schemas"
NOW = datetime(2026, 9, 5, 12, 0, 0, tzinfo=UTC)
DIGEST_A = "a" * 64
DIGEST_B = "b" * 64
DIGEST_C = "c" * 64
COMMIT = "4a9af98b3851ac97f04c391454a0a2712f41cb4b"
VERSION = "0.1.0-beta.1"
SOURCE_DATE_EPOCH = 1_777_777_777
HARDWARE_UUID = "00000000-0000-4000-8000-000000000001"
HARDWARE_SHA256 = sha256(HARDWARE_UUID.encode("ascii")).hexdigest()
CORE_LEAF_SHA256 = "d" * 64
BOOT_SHA256 = sha256(b"synthetic-boot").hexdigest()
TOOL_VERSIONS = {
    name: {"version": version, "sha256": DIGEST_A, "source": source}
    for name, version, source in (
        ("bandit", "locked-by-uv", "uv.lock"),
        ("check-model-manifest", "source-bound", "git commit"),
        ("cyclonedx-npm", "locked-by-pnpm", "pnpm-lock.yaml"),
        ("cyclonedx-py", "locked-by-uv", "uv.lock"),
        ("gitleaks", "external-pinned-runner-tool", "workflow runner image"),
        ("mypy", ">=1.17,<2", "pyproject.toml"),
        ("openapi-client-drift", "source-bound", "git commit"),
        ("pip-audit", "locked-by-uv", "uv.lock"),
        ("pip-licenses", "locked-by-uv", "uv.lock"),
        ("pnpm", "10.15.0", "GitHub Actions setup-pnpm"),
        ("pnpm-audit", "locked-by-pnpm", "pnpm-lock.yaml"),
        ("pnpm-licenses", "locked-by-pnpm", "pnpm-lock.yaml"),
        ("pytest", ">=8.4,<9", "pyproject.toml"),
        ("ruff", ">=0.12,<1", "pyproject.toml"),
        ("security-gate", "source-bound", "git commit"),
        ("semgrep", "locked-by-uv", "uv.lock"),
        ("uv", "0.8.13", "GitHub Actions setup-uv"),
        ("verify-private-data", "source-bound", "git commit"),
    )
}


class FixedClock:
    def __init__(self, value: datetime = NOW) -> None:
        self.value = value

    def now(self) -> datetime:
        return self.value


@dataclass(frozen=True, slots=True)
class Candidate:
    version: str = VERSION
    commit: str = COMMIT
    source_date_epoch: int = SOURCE_DATE_EPOCH
    installed_artifact_sha256: str = DIGEST_B
    fact_hashes: Mapping[str, str] = dataclasses.field(
        default_factory=lambda: {
            "process_tree": sha256(b"process_tree").hexdigest(),
            "dns": sha256(b"dns").hexdigest(),
            "listeners": sha256(b"listeners").hexdigest(),
            "sockets": sha256(b"sockets").hexdigest(),
            "packet_egress": sha256(b"packet_egress").hexdigest(),
            "lan_scan": sha256(b"lan_scan").hexdigest(),
            "outer_scan": sha256(b"outer_scan").hexdigest(),
        }
    )

    def target_fact_sha256(self, role: str) -> str:
        return self.fact_hashes[role]


@dataclass(frozen=True, slots=True)
class ToolResult:
    returncode: int = 0
    stdout: str = "ok\n"
    stderr: str = ""


@dataclass(frozen=True, slots=True)
class TargetEvidenceIdentity:
    key_id: str = "target-evidence-ed25519-v1:synthetic000000"
    cert_fingerprint: str = "e" * 64


@dataclass(frozen=True, slots=True)
class SignedKeys:
    private_key: Ed25519PrivateKey
    signer: evidence.EvidenceSigningService


def _public_key_b64(private_key: Ed25519PrivateKey) -> str:
    raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(raw).decode("ascii")


def make_signer(key_id: str, purpose: str, now: datetime = NOW) -> SignedKeys:
    private_key = Ed25519PrivateKey.generate()
    return SignedKeys(
        private_key, evidence.EvidenceSigner(key_id, purpose, private_key, FixedClock(now))
    )


def signer_specs(now: datetime = NOW) -> dict[str, SignedKeys]:
    return {
        "qualification": make_signer("qualification-v1", "qualification", now),
        "security": make_signer("security-v1", "security", now),
        "collection_request": make_signer("collection-request-v1", "collection_request", now),
        "target_commissioning": make_signer(
            "target-commissioning-owner-v1", "target_commissioning", now
        ),
        "target_runtime": make_signer("target-runtime-v1", "target_runtime", now),
        "network_scan": make_signer("network-scan-v1", "network_scan", now),
    }


def schema(name: str) -> dict[str, Any]:
    return cast(
        dict[str, Any],
        evidence.parse_control_json(
            SCHEMA_ROOT / name, max_bytes=512 * 1024, require_canonical=False
        ),
    )


def build_registry(
    tmp_path: Path,
    keys: Mapping[str, SignedKeys],
    *,
    now: datetime = NOW,
    mutation: str | None = None,
) -> evidence.SignerRegistry:
    signers: list[dict[str, Any]] = []
    for purpose, signed in sorted(keys.items()):
        role = "owner" if purpose == "target_commissioning" else "automation"
        signers.append(
            {
                "key_id": signed.signer.key_id,
                "algorithm": "Ed25519",
                "public_key_b64": _public_key_b64(signed.private_key),
                "key_role": role,
                "purposes": [purpose],
                "not_before": (now - timedelta(days=1)).isoformat(),
                "not_after": (now + timedelta(days=30)).isoformat(),
                "revoked_at": None,
            }
        )
    if mutation == "wrong_purpose":
        signers[0]["purposes"] = ["security"]
    elif mutation == "wrong_key_role":
        signers[0]["key_role"] = "owner"
    elif mutation == "wrong_algorithm":
        signers[0]["algorithm"] = "Ed25519ph"
    elif mutation == "expired":
        signers[0]["not_after"] = (now - timedelta(seconds=1)).isoformat()
    elif mutation == "revoked":
        signers[0]["revoked_at"] = (now - timedelta(seconds=1)).isoformat()
    elif mutation == "duplicate_public_key_alias":
        duplicate = dict(signers[0])
        duplicate["key_id"] = "duplicate-alias-v1"
        signers.append(duplicate)
    registry_value = {
        "schema_version": "tuntun.evidence-signers.v1",
        "signers": signers,
    }
    registry_path = tmp_path / "evidence-signers-v1.json"
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_bytes(evidence.canonical(registry_value))
    if mutation == "noncanonical":
        registry_path.write_text(
            '{"signers":[],"schema_version":"tuntun.evidence-signers.v1"}', encoding="utf-8"
        )
    elif mutation == "duplicate_key":
        raw = registry_path.read_bytes()
        registry_path.write_bytes(raw.replace(b'"key_id":"', b'"key_id":"duplicate","key_id":"', 1))
    elif mutation == "oversize":
        registry_path.write_bytes(b" " * (131_073))
    elif mutation == "overdeep":
        registry_path.write_bytes(
            b'{"schema_version":"tuntun.evidence-signers.v1","signers":'
            + b"[" * 33
            + b"]" * 33
            + b"}"
        )
    elif mutation == "flat_overflow":
        registry_path.write_bytes(
            b'{"schema_version":"tuntun.evidence-signers.v1","signers":['
            + b",".join(b'{"key_id":"x"}' for _ in range(5000))
            + b"]}"
        )
    return evidence.SignerRegistry.load(
        SCHEMA_ROOT / "evidence-signers-v1.schema.json", registry_path
    )


def resign(
    original: evidence.SignedEvidence,
    signed: SignedKeys,
    payload: Mapping[str, Any],
    *,
    now: datetime = NOW,
) -> evidence.SignedEvidence:
    signed.signer.clock.value = now  # type: ignore[attr-defined]
    return signed.signer.sign(dict(payload))


def artifact_inventory(root: Path, candidate: Candidate) -> tuple[dict[str, Any], ...]:
    roles = (
        "admin_assets",
        "license_inventory",
        "model_manifest",
        "npm_sbom",
        "provenance",
        "python_sbom",
        "python_wheels",
        "reachy_package",
        "reachy_package_manifest",
        "reachy_package_sha256",
        "source_archive",
    )
    items = []
    for role in roles:
        path = Path("dist") / f"{role}.txt"
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        body = f"{role}:{candidate.version}:{candidate.commit}\n".encode()
        target.write_bytes(body)
        items.append(
            {
                "role": role,
                "path": path.as_posix(),
                "sha256": sha256(body).hexdigest(),
                "size": len(body),
                "platform": "source" if role == "source_archive" else "darwin-arm64",
                "toolchain": "uv-0.8.13+pnpm-10.15.0",
            }
        )
    return tuple(items)


class QualificationBuild:
    def __init__(self, artifacts: tuple[dict[str, Any], ...], *, salt: str = "") -> None:
        self.artifacts = artifacts
        self.manifest = evidence.canonical({"artifacts": artifacts, "salt": salt})
        self.bytes_by_role = {
            item["role"]: f"{item['sha256']}:{salt}".encode("ascii") for item in artifacts
        }


class QualificationRunner:
    def __init__(self, root: Path, candidate: Candidate) -> None:
        self.root = root
        self.candidate = candidate
        self.calls: list[str] = []
        self.build_calls: list[str] = []
        self.scanner_identities = {"lan": ("lan-scanner-v1",), "outer": ("outer-scanner-v1",)}
        self.scan_targets = {"lan": "192.168.50.10", "outer": "203.0.113.10"}
        self.valid_until = NOW + timedelta(days=7)
        self.identity = TargetEvidenceIdentity()
        self.current_core_leaf_fingerprint_calls = 0
        self.rebuild_after_qualification = False
        self.wrong_installed_bytes = False
        self.omitted_steps: set[str] = set()
        self.artifacts = artifact_inventory(root, candidate)

    def assert_clean_frozen_commit(self, commit: str) -> None:
        assert commit == self.candidate.commit
        self.calls.append("assert_clean_frozen_commit")

    def build_qualification(self, _candidate: Candidate, label: str) -> QualificationBuild:
        self.calls.append(f"build_{label.replace('-', '_')}")
        self.build_calls.append(label)
        salt = (
            "different"
            if (self.rebuild_after_qualification or self.wrong_installed_bytes)
            and label.endswith("b")
            else ""
        )
        return QualificationBuild(self.artifacts, salt=salt)

    def require_clean_uncommissioned_target(self) -> None:
        self.calls.append("assert_clean_uncommissioned_target")

    def run_checked(self, _command: tuple[str, ...]) -> SimpleNamespace:
        self.calls.append("commission_target")
        return SimpleNamespace(stdout=f'"IOPlatformUUID" = "{HARDWARE_UUID}"\n')

    def parse_single_platform_uuid(self, raw: str) -> str:
        assert HARDWARE_UUID in raw
        return HARDWARE_UUID

    def provision_target_evidence_identity(self, **kwargs: Any) -> TargetEvidenceIdentity:
        assert kwargs["namespace"] == "tuntun.release.qualification-target.v1"
        assert kwargs["hardware_identity_sha256"] == HARDWARE_SHA256
        self.calls.append("provision_target_evidence_identity")
        return self.identity

    def require_local_owner_passkey_review(self, payload: Mapping[str, Any]) -> None:
        assert "installed_core_leaf_fingerprint" not in payload

    def current_core_leaf_fingerprint(self) -> str:
        self.current_core_leaf_fingerprint_calls += 1
        return CORE_LEAF_SHA256

    def install_evidence_pending_exact_bytes(self, *_args: Any, **_kwargs: Any) -> None:
        if "evidence_pending_install" not in self.omitted_steps:
            self.calls.append("install_evidence_pending_exact_bytes")

    def verify_evidence_pending_install(self, *_args: Any, **_kwargs: Any) -> None:
        if "evidence_pending_install" not in self.omitted_steps:
            self.calls.append("verify_evidence_pending_install")

    def sha256_envelope(self, envelope: evidence.SignedEvidence) -> str:
        return evidence.signed_envelope_sha256(envelope)

    def now(self) -> datetime:
        return NOW

    def omit_preparation(self, step: str) -> None:
        self.omitted_steps.add(step)

    def mutate_after_qualification(self, mutation: str) -> None:
        if mutation == "later_rebuild":
            self.rebuild_after_qualification = True
        elif mutation == "wrong_installed_bytes":
            self.wrong_installed_bytes = True


class PacketObservation:
    stdout = "1693915200.1 IP 192.168.50.10.8787 > 192.168.50.20.50100: tcp 0\n"


class TargetRunner:
    def __init__(self, parent: ReleaseEvidenceRunner) -> None:
        self.parent = parent
        self.commands: list[tuple[str, ...]] = []
        self.packet_header_capture_started = False
        self.packet_payload_bytes_retained = 0
        self.endpoint_count_raw_fact_roles: set[str] = set()

    def read_clock_attestation(self) -> dict[str, Any]:
        return {
            "source": "signed_ntp_v1",
            "offset_us": 0,
            "uncertainty_us": 250_000,
            "attested_at": self.now().isoformat(),
        }

    def verify_clock_attestation(self, attestation: Mapping[str, Any], **kwargs: Any) -> None:
        assert attestation["source"] == kwargs["source"]
        assert attestation["uncertainty_us"] <= kwargs["max_uncertainty_us"]

    def now(self) -> datetime:
        return self.parent.now()

    def run_checked(self, command: tuple[str, ...]) -> SimpleNamespace:
        self.commands.append(command)
        if command == ("ioreg", "-rd1", "-c", "IOPlatformExpertDevice"):
            return SimpleNamespace(stdout=f'"IOPlatformUUID" = "{HARDWARE_UUID}"\n')
        if command == ("sysctl", "-n", "kern.boottime"):
            return SimpleNamespace(stdout="synthetic-boot\n")
        if command[:2] == ("openssl", "x509"):
            pairs = ":".join(CORE_LEAF_SHA256[index : index + 2] for index in range(0, 64, 2))
            return SimpleNamespace(stdout=f"sha256 Fingerprint={pairs}\n")
        return SimpleNamespace(stdout="synthetic\n")

    @contextmanager
    def packet_header_observation(self, command: tuple[str, ...]) -> Any:
        self.commands.append(command)
        self.packet_header_capture_started = True
        yield PacketObservation()

    def run_content_free_controlled_turn(self) -> None:
        self.commands.append(("tuntunctl", "controlled-turn", "--no-content"))

    def write_minimized_fact(self, role: str, raw_value: str) -> dict[str, Any]:
        assert raw_value
        return {"sha256": self.parent.candidate.target_fact_sha256(role), "size": len(raw_value)}

    def unexpected_endpoint_count(
        self, _artifacts: Mapping[str, Any], *, raw_facts: Mapping[str, str]
    ) -> int:
        self.endpoint_count_raw_fact_roles = set(raw_facts)
        return 0

    def collector_version(self) -> str:
        return "target-runtime-collector-test"

    def require_target_evidence_identity(self, **kwargs: Any) -> None:
        assert kwargs["namespace"] == "tuntun.release.qualification-target.v1"
        assert kwargs["hardware_identity_sha256"] == HARDWARE_SHA256
        assert kwargs["key_id"] == self.parent.qualification.identity.key_id
        assert kwargs["cert_fingerprint"] == self.parent.qualification.identity.cert_fingerprint


class Scanner:
    def __init__(self, parent: ReleaseEvidenceRunner, vantage: str) -> None:
        self.parent = parent
        self.vantage = vantage
        self.commands: list[tuple[str, ...]] = []

    def require_identity_in(self, identities: tuple[str, ...]) -> None:
        assert self.identity() in identities

    def read_clock_attestation(self) -> dict[str, Any]:
        return {
            "source": "signed_ntp_v1",
            "offset_us": 0,
            "uncertainty_us": 250_000,
            "attested_at": self.now().isoformat(),
        }

    def verify_clock_attestation(self, attestation: Mapping[str, Any], **kwargs: Any) -> None:
        assert attestation["source"] == kwargs["source"]
        assert attestation["uncertainty_us"] <= kwargs["max_uncertainty_us"]

    def now(self) -> datetime:
        return self.parent.now()

    def require_target_evidence_peer(self, **kwargs: Any) -> None:
        assert kwargs["namespace"] == "tuntun.release.qualification-target.v1"
        assert kwargs["key_id"] == self.parent.qualification.identity.key_id
        assert kwargs["cert_fingerprint"] == self.parent.qualification.identity.cert_fingerprint

    def run_checked(self, command: tuple[str, ...]) -> SimpleNamespace:
        self.commands.append(command)
        self.parent.network_scan_calls.append(command)
        return SimpleNamespace(stdout="<nmaprun></nmaprun>")

    def parse_nmap_xml(self, raw: str) -> SimpleNamespace:
        assert raw.startswith("<nmaprun")
        return SimpleNamespace(unexpected_open_ports=())

    def write_minimized_scan_fact(self, vantage: str, _result: SimpleNamespace) -> SimpleNamespace:
        role = "lan_scan" if vantage == "lan" else "outer_scan"
        return SimpleNamespace(sha256=self.parent.candidate.target_fact_sha256(role), size=64)

    def identity(self) -> str:
        return f"{self.vantage}-scanner-v1"

    def version(self) -> str:
        return f"{self.vantage}-scanner-test"


class ReleaseEvidenceRunner:
    def __init__(
        self, tmp_path: Path, candidate: Candidate, keys: Mapping[str, SignedKeys]
    ) -> None:
        self.tmp_path = tmp_path
        self.candidate = candidate
        self.keys = keys
        self.calls: list[tuple[str, ...]] = []
        self.build_calls: tuple[()] = ()
        self.private_scan_roots: tuple[str, ...] = ()
        self.evidence_pending_install_verified = False
        self.target_execution_requests: list[str] = []
        self.cleanup_calls = 0
        self.network_scan_calls: list[tuple[str, ...]] = []
        self._uuid_counter = 0
        self._tick = 1_000_000_000
        self._now = NOW
        self._schemas = {
            "qualification_artifact": schema("qualification-artifact-manifest-v1.schema.json"),
            "target_commissioning": schema("target-commissioning-receipt-v1.schema.json"),
            "collection_request": schema("collection-request-v1.schema.json"),
            "target_runtime": schema("target-runtime-receipt-v1.schema.json"),
            "lan_scan": schema("target-network-scan-receipt-v1.schema.json"),
            "outer_scan": schema("target-network-scan-receipt-v1.schema.json"),
            "security": schema("security-evidence-v1.schema.json"),
        }
        self.registry = build_registry(tmp_path, keys)
        self.qualification = QualificationRunner(tmp_path, candidate)
        self.runtime_root = tmp_path / "runtime"
        self.config_root = tmp_path / "config"
        self._install_runtime_dirs()
        self.target_runner = TargetRunner(self)
        self.scanners = {"lan": Scanner(self, "lan"), "outer": Scanner(self, "outer")}

    def _install_runtime_dirs(self) -> None:
        release = self.runtime_root / "releases" / VERSION
        release.mkdir(parents=True)
        manifest = {
            "schema_version": "tuntun.installed-release.v1",
            "version": VERSION,
            "commit": COMMIT,
            "installed_artifact_sha256": DIGEST_B,
        }
        installed_record = release.with_name(release.name + ".installed-release.json")
        installed_record.write_bytes(evidence.canonical(manifest))
        (self.runtime_root / "current").symlink_to(release)
        (self.config_root / "tls").mkdir(parents=True)
        (self.config_root / "tls" / "core-cert.pem").write_text(
            "synthetic cert\n", encoding="utf-8"
        )
        (self.config_root / "config.json").write_bytes(b'{"schema_version":"synthetic"}')

    def run(self, argv: tuple[str, ...]) -> ToolResult:
        self.calls.append(argv)
        if argv[:3] == ("uv", "run", "python") and argv[3] == "scripts/verify_private_data.py":
            self.private_scan_roots = argv[4:]
        return ToolResult()

    def target_receipt_schemas(self) -> Mapping[str, dict[str, Any]]:
        return self._schemas

    def signer_registry(self) -> evidence.SignerRegistry:
        return self.registry

    def now(self) -> datetime:
        current = self._now
        self._now = self._now + timedelta(seconds=1)
        return current

    def monotonic_ns(self) -> int:
        self._tick += 1_000_000_000
        return self._tick

    def qualification_root(self) -> Path:
        return self.tmp_path

    def require_evidence_pending_install(
        self,
        target_host_id: str,
        qualification_manifest_sha256: str,
        role_paths: Mapping[str, Path],
    ) -> None:
        assert target_host_id
        assert qualification_manifest_sha256
        assert "reachy_package" in role_paths
        self.evidence_pending_install_verified = True

    def target_collector(self) -> TargetRunner:
        self.target_execution_requests.append("target_runtime")
        return self.target_runner

    def network_scanner(self, vantage: str) -> Scanner:
        self.target_execution_requests.append(f"{vantage}_scan")
        return self.scanners[vantage]

    def evidence_signer(self, purpose: str) -> evidence.EvidenceSigningService:
        signer = self.keys[purpose].signer
        clock = getattr(signer, "clock", None)
        if clock is not None:
            clock.value = self._now
        return signer

    def new_uuid(self) -> uuid.UUID:
        self._uuid_counter += 1
        return uuid.UUID(int=self._uuid_counter)

    def random_bytes(self, size: int) -> bytes:
        return bytes([self._uuid_counter % 251]) * size

    def config_sha256(self) -> str:
        from scripts.collect_target_runtime import _tree_sha256

        return _tree_sha256(self.config_root)

    def tool_versions(self) -> Mapping[str, Any]:
        return TOOL_VERSIONS

    def scan_results(self, _results: Mapping[str, ToolResult]) -> Mapping[str, Any]:
        return {
            "vulnerabilities": {"critical": 0, "high": 0, "suppressed": 0},
            "secrets": {"findings": 0, "scope": "all_reachable_history"},
            "private_data": {"roots": list(self.private_scan_roots), "findings": 0},
        }

    def sboms(self) -> Mapping[str, Any]:
        return {
            "python": [{"name": "tuntun-core", "version": VERSION, "sha256": DIGEST_A}],
            "npm": [{"name": "@tuntun/admin", "version": VERSION, "sha256": DIGEST_A}],
        }

    def licenses(self) -> Mapping[str, Any]:
        return {"allowed": ["Apache-2.0", "MIT", "BSD-3-Clause"], "review": [], "denied": []}

    def sha256(self, _path: str) -> str:
        return DIGEST_C

    def qualification_manifest_artifact(self, envelope: evidence.SignedEvidence) -> dict[str, Any]:
        body = evidence.canonical(envelope.model_dump(mode="json"))
        return {
            "role": "qualification_manifest",
            "path": "security/evidence/qualification-manifest.synthetic.json",
            "sha256": sha256(body).hexdigest(),
            "size": len(body),
            "platform": "all",
            "toolchain": "tuntun-evidence-v1",
        }

    def provenance(self) -> Mapping[str, Any]:
        return {
            "builder": "synthetic-local",
            "build_type": "tuntun.phase1.release-evidence.v1",
            "source_commit": COMMIT,
            "source_date_epoch": SOURCE_DATE_EPOCH,
        }

    def cleanup_partial_evidence(self) -> None:
        self.cleanup_calls += 1
        shutil.rmtree(self.tmp_path / "partial-evidence", ignore_errors=True)


def make_qualification_envelope(
    candidate: Candidate,
    runner: QualificationRunner,
    signer: evidence.EvidenceSigningService,
) -> evidence.SignedEvidence:
    from scripts.qualify_release_artifacts import qualify

    return qualify(candidate, runner, signer)


def make_commissioning_envelope(
    runner: QualificationRunner,
    owner_signer: evidence.EvidenceSigningService,
    qualification_manifest_sha256: str,
) -> evidence.SignedEvidence:
    from scripts.commission_release_target import commission_target

    return commission_target(
        runner,
        owner_signer,
        runner.scanner_identities,
        runner.scan_targets,
        runner.valid_until,
        qualification_manifest_sha256,
    )


@dataclass(frozen=True, slots=True)
class TargetReceiptSet:
    candidate: Candidate
    keys: Mapping[str, SignedKeys]
    registry: evidence.SignerRegistry
    schemas: Mapping[str, dict[str, Any]]
    commissioning: evidence.SignedEvidence
    requests: Mapping[str, evidence.SignedEvidence]
    receipts: Mapping[str, evidence.SignedEvidence]
    brackets: Mapping[str, CollectionBracket]
    runner: ReleaseEvidenceRunner
    verification_now: datetime
    verification_monotonic_ns: int


def make_target_receipts(tmp_path: Path) -> TargetReceiptSet:
    from scripts.collect_target_runtime import collect_target_runtime
    from scripts.run_network_vantage_scan import scan_target

    candidate = Candidate()
    keys = signer_specs()
    runner = ReleaseEvidenceRunner(tmp_path, candidate, keys)
    qualification = make_qualification_envelope(
        candidate, runner.qualification, keys["qualification"].signer
    )
    commissioning = make_commissioning_envelope(
        runner.qualification,
        keys["target_commissioning"].signer,
        evidence.signed_envelope_sha256(qualification),
    )
    run_id = str(runner.new_uuid())
    requests: dict[str, evidence.SignedEvidence] = {}
    receipts: dict[str, evidence.SignedEvidence] = {}
    brackets: dict[str, CollectionBracket] = {}

    def request_for(role: str, ordinal: int) -> evidence.SignedEvidence:
        sent = runner.monotonic_ns()
        payload = {
            "schema_version": "tuntun.collection-request.v1",
            "run_id": run_id,
            "request_id": str(runner.new_uuid()),
            "nonce_b64": base64.b64encode(runner.random_bytes(32)).decode("ascii"),
            "role": role,
            "ordinal": ordinal,
            "sent_monotonic_ns": sent,
            "max_rtt_ns": 30_000_000_000,
        }
        return keys["collection_request"].signer.sign(payload)

    def add(
        role: str, ordinal: int, receipt: evidence.SignedEvidence, request: evidence.SignedEvidence
    ) -> None:
        payload = request.payload
        sent = payload["sent_monotonic_ns"]
        received = sent + 1_000_000_000
        requests[role] = request
        receipts[role] = receipt
        brackets[role] = CollectionBracket(
            role=role,
            ordinal=ordinal,
            run_id=payload["run_id"],
            request_id=payload["request_id"],
            nonce_b64=payload["nonce_b64"],
            request_bracket_commitment=sha256(evidence.canonical(payload)).hexdigest(),
            request_envelope_sha256=evidence.signed_envelope_sha256(request),
            sent_monotonic_ns=sent,
            received_monotonic_ns=received,
            max_rtt_ns=30_000_000_000,
            sent_at=(NOW - timedelta(minutes=5)).isoformat(),
            received_at=(NOW + timedelta(minutes=5)).isoformat(),
            receipt_sha256=evidence.signed_envelope_sha256(receipt),
        )

    runtime_request = request_for("target_runtime", 0)
    runtime = collect_target_runtime(
        commissioning,
        runner.target_receipt_schemas()["target_commissioning"],
        runtime_request,
        runner.target_receipt_schemas()["collection_request"],
        runner.registry,
        runner.target_runner,
        keys["target_runtime"].signer,
        runtime_root=runner.runtime_root,
        config_root=runner.config_root,
    )
    add("target_runtime", 0, runtime, runtime_request)

    lan_request = request_for("lan_scan", 1)
    lan = scan_target(
        commissioning,
        runner.target_receipt_schemas()["target_commissioning"],
        lan_request,
        runner.target_receipt_schemas()["collection_request"],
        runtime,
        runner.target_receipt_schemas()["target_runtime"],
        runner.registry,
        "lan",
        runner.scanners["lan"],
        keys["network_scan"].signer,
    )
    add("lan_scan", 1, lan, lan_request)

    outer_request = request_for("outer_scan", 2)
    outer = scan_target(
        commissioning,
        runner.target_receipt_schemas()["target_commissioning"],
        outer_request,
        runner.target_receipt_schemas()["collection_request"],
        runtime,
        runner.target_receipt_schemas()["target_runtime"],
        runner.registry,
        "outer",
        runner.scanners["outer"],
        keys["network_scan"].signer,
    )
    add("outer_scan", 2, outer, outer_request)

    return TargetReceiptSet(
        candidate=candidate,
        keys=keys,
        registry=runner.registry,
        schemas=runner.target_receipt_schemas(),
        commissioning=commissioning,
        requests=requests,
        receipts=receipts,
        brackets=brackets,
        runner=runner,
        verification_now=NOW + timedelta(minutes=2),
        verification_monotonic_ns=brackets["outer_scan"].received_monotonic_ns + 1_000_000_000,
    )
