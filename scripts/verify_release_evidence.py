from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

import jsonschema  # type: ignore[import-untyped]
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.collect_release_evidence import (  # noqa: E402
    COLLECTION_ROLES,
    MAX_OBSERVATION_NS,
    MAX_RTT_NS,
    REQUIRED_PREFIXES,
)
from scripts.evidence import (  # noqa: E402
    MAX_SIGNED_EVIDENCE_BYTES,
    SignedEvidence,
    SignerRegistry,
    open_signed_evidence,
    parse_control_json,
    parse_control_json_bytes,
    parse_signed_evidence,
    read_stable_bytes,
)
from scripts.qualify_release_artifacts import QUALIFIED_DISTRIBUTABLE_ROLES  # noqa: E402

REQUIRED_SCHEMA_FILES = frozenset(
    {
        "security-evidence-v1.schema.json",
        "evidence-signers-v1.schema.json",
        "collection-request-v1.schema.json",
        "target-runtime-receipt-v1.schema.json",
        "target-network-scan-receipt-v1.schema.json",
        "target-commissioning-receipt-v1.schema.json",
        "qualification-artifact-manifest-v1.schema.json",
    }
)
FORBIDDEN_PRIVATE_PATH = re.compile(r"/Users/|/private/var/folders/|/var/folders/")
TOOL_RECORD_NAME = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,63}$")
DIGEST = re.compile(r"^[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
SAFE_ARTIFACT_PATH = re.compile(r"^[A-Za-z0-9._/-]+$")
REQUIRED_SECURITY_ARTIFACT_ROLES = frozenset(
    {*QUALIFIED_DISTRIBUTABLE_ROLES, "qualification_manifest"}
)
REQUIRED_TARGET_HASH_KEYS = frozenset(
    {
        "target_commissioning",
        "target_runtime",
        "lan_scan",
        "outer_scan",
        "request_target_runtime",
        "request_lan_scan",
        "request_outer_scan",
    }
)
REQUIRED_SECURITY_TOOL_NAMES = frozenset(
    {
        "bandit",
        "check-model-manifest",
        "cyclonedx-npm",
        "cyclonedx-py",
        "gitleaks",
        "mypy",
        "pip-audit",
        "pip-licenses",
        "pnpm",
        "pnpm-audit",
        "pnpm-licenses",
        "pytest",
        "ruff",
        "semgrep",
        "uv",
        "verify-private-data",
    }
)
LICENSE_POLICY_KEYS = frozenset(
    {
        "schema_version",
        "candidate_version",
        "default_decision",
        "allow",
        "review",
        "deny",
        "model_policy",
    }
)
LICENSE_ALLOW = ("Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "MIT")
LICENSE_REVIEW = ("MPL-2.0", "PSF-2.0", "Unicode-DFS-2016")
LICENSE_DENY = ("AGPL-1.0", "AGPL-3.0", "CC-BY-NC-4.0", "GPL-2.0", "GPL-3.0", "Non-Commercial")
MODEL_POLICY = {
    "public_artifacts_exclude_weights": True,
    "required_fields": ["model_id", "source", "license", "sha256", "provenance"],
}


def _schema_paths(schema_root: Path) -> tuple[Path, ...]:
    paths = tuple(sorted(schema_root.glob("*.schema.json")))
    missing = REQUIRED_SCHEMA_FILES - {path.name for path in paths}
    if missing:
        raise ValueError(f"missing release evidence schemas: {sorted(missing)}")
    return paths


def _assert_closed_objects(value: Any, path: str = "$") -> None:
    if isinstance(value, Mapping):
        if value.get("type") == "object" and value.get("additionalProperties") is not False:
            raise ValueError(f"open object schema at {path}")
        for key, item in value.items():
            _assert_closed_objects(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            _assert_closed_objects(item, f"{path}[{index}]")


def check_schemas(schema_root: Path, registry_path: Path) -> None:
    for path in _schema_paths(schema_root):
        raw = read_stable_bytes(path, max_bytes=524_288)
        text = raw.decode("utf-8")
        if FORBIDDEN_PRIVATE_PATH.search(text):
            raise ValueError(f"schema contains a private local path: {path}")
        schema = parse_control_json_bytes(raw, max_bytes=524_288, require_canonical=False)
        jsonschema.Draft202012Validator.check_schema(schema)
        _assert_closed_objects(schema)
    SignerRegistry.load(schema_root / "evidence-signers-v1.schema.json", registry_path)


def check_tool_versions(path: Path) -> None:
    raw = parse_control_json(path, max_bytes=262_144, require_canonical=False)
    if raw.get("schema_version") != "tuntun.release-tool-versions.v1":
        raise ValueError("wrong tool-version schema")
    tools = raw.get("tools")
    if not isinstance(tools, Mapping):
        raise ValueError("tool-version tools missing")
    commands: dict[str, str] = {}
    for name, record in tools.items():
        if not isinstance(name, str) or TOOL_RECORD_NAME.fullmatch(name) is None:
            raise ValueError("tool record name invalid")
        if not isinstance(record, Mapping):
            raise ValueError(f"tool record is not an object: {name}")
        if set(record) != {"command", "version", "source"}:
            raise ValueError(f"tool record is not closed: {name}")
        for field in ("command", "version", "source"):
            value = record[field]
            if not isinstance(value, str) or not value or "\n" in value or "\x00" in value:
                raise ValueError(f"tool record field invalid: {name}.{field}")
            if FORBIDDEN_PRIVATE_PATH.search(value):
                raise ValueError(f"tool record contains a private local path: {name}.{field}")
        command = record["command"]
        if command in commands:
            raise ValueError(f"duplicate release tool command: {command}")
        commands[command] = name
    for required in REQUIRED_PREFIXES:
        if required not in commands:
            raise ValueError(f"release tool command missing: {required}")


def check_license_policy(path: Path) -> None:
    raw = read_stable_bytes(path, max_bytes=65_536)
    text = raw.decode("utf-8")
    if FORBIDDEN_PRIVATE_PATH.search(text):
        raise ValueError("license-policy contains a private local path")
    value = yaml.safe_load(text)
    if (
        not isinstance(value, Mapping)
        or value.get("schema_version") != "tuntun.release-license-policy.v1"
    ):
        raise ValueError("wrong license-policy schema")
    if set(value) != LICENSE_POLICY_KEYS:
        raise ValueError("license-policy fields are not closed")
    if value.get("candidate_version") != "0.1.0-beta.1":
        raise ValueError("license-policy candidate version")
    if value.get("default_decision") != "review":
        raise ValueError("license default must be review")
    if (
        value.get("allow") != list(LICENSE_ALLOW)
        or value.get("review") != list(LICENSE_REVIEW)
        or value.get("deny") != list(LICENSE_DENY)
    ):
        raise ValueError("license-policy allow/review/deny drift")
    if value.get("model_policy") != MODEL_POLICY:
        raise ValueError("model weights must stay outside public artifacts")


def _require_digest(value: object, label: str) -> str:
    if type(value) is not str or DIGEST.fullmatch(value) is None:
        raise ValueError(label)
    return value


def _require_commit(value: object, label: str) -> str:
    if type(value) is not str or COMMIT.fullmatch(value) is None:
        raise ValueError(label)
    return value


def _safe_artifact_path(value: object) -> str:
    if (
        type(value) is not str
        or not 1 <= len(value) <= 512
        or SAFE_ARTIFACT_PATH.fullmatch(value) is None
        or value.startswith("/")
        or any(part in {"", ".", ".."} for part in value.split("/"))
    ):
        raise ValueError("security evidence artifact path")
    return value


def _validate_tool_versions(value: object) -> None:
    if not isinstance(value, Mapping) or set(value) != REQUIRED_SECURITY_TOOL_NAMES:
        raise ValueError("security evidence incomplete")
    for name, record in value.items():
        if not isinstance(name, str) or not isinstance(record, Mapping):
            raise ValueError("security evidence incomplete")
        if set(record) != {"version", "sha256", "source"}:
            raise ValueError("security evidence incomplete")
        if (
            type(record["version"]) is not str
            or not record["version"]
            or type(record["source"]) is not str
            or not record["source"]
        ):
            raise ValueError("security evidence incomplete")
        _require_digest(record["sha256"], "security evidence binding")


def _validate_collection_brackets(value: object, hashes: Mapping[str, Any]) -> None:
    if not isinstance(value, Sequence) or isinstance(value, (str, bytes)) or len(value) != 3:
        raise ValueError("security evidence incomplete")
    request_ids: set[str] = set()
    nonces: set[str] = set()
    run_ids: set[str] = set()
    previous_received: int | None = None
    first_sent: int | None = None
    for index, (role, item) in enumerate(zip(COLLECTION_ROLES, value, strict=True)):
        if not isinstance(item, Mapping):
            raise ValueError("security evidence incomplete")
        if item.get("role") != role or item.get("ordinal") != index:
            raise ValueError("security evidence binding")
        if item.get("max_rtt_ns") != MAX_RTT_NS:
            raise ValueError("security evidence binding")
        sent = item.get("sent_monotonic_ns")
        received = item.get("received_monotonic_ns")
        if type(sent) is not int or type(received) is not int or not sent < received:
            raise ValueError("security evidence binding")
        if received - sent > MAX_RTT_NS:
            raise ValueError("security evidence binding")
        if previous_received is not None and previous_received > sent:
            raise ValueError("security evidence binding")
        previous_received = received
        first_sent = sent if first_sent is None else first_sent
        request_hash = _require_digest(
            item.get("request_envelope_sha256"), "security evidence binding"
        )
        receipt_hash = _require_digest(item.get("receipt_sha256"), "security evidence binding")
        if hashes.get(f"request_{role}") != request_hash or hashes.get(role) != receipt_hash:
            raise ValueError("security evidence binding")
        request_id = item.get("request_id")
        nonce = item.get("nonce_b64")
        run_id = item.get("run_id")
        if type(request_id) is not str or type(nonce) is not str or type(run_id) is not str:
            raise ValueError("security evidence binding")
        request_ids.add(request_id)
        nonces.add(nonce)
        run_ids.add(run_id)
    if (
        len(request_ids) != 3
        or len(nonces) != 3
        or len(run_ids) != 1
        or first_sent is None
        or previous_received is None
        or previous_received - first_sent > MAX_OBSERVATION_NS
    ):
        raise ValueError("security evidence binding")


def verify_security_evidence_payload(
    payload: Mapping[str, Any],
    *,
    expected_version: str,
    expected_commit: str,
    expected_qualification_manifest_sha256: str | None = None,
) -> Mapping[str, Any]:
    if payload.get("candidate_version") != expected_version:
        raise ValueError("security evidence binding")
    commit = _require_commit(payload.get("commit"), "security evidence binding")
    if commit != expected_commit:
        raise ValueError("security evidence binding")
    if type(payload.get("source_date_epoch")) is not int:
        raise ValueError("security evidence binding")
    provenance = payload.get("provenance")
    if (
        not isinstance(provenance, Mapping)
        or provenance.get("source_commit") != commit
        or provenance.get("source_date_epoch") != payload["source_date_epoch"]
        or provenance.get("build_type") != "tuntun.phase1.release-evidence.v1"
    ):
        raise ValueError("security evidence binding")
    _validate_tool_versions(payload.get("tool_versions"))
    scan_results = payload.get("scan_results")
    if not isinstance(scan_results, Mapping):
        raise ValueError("security evidence incomplete")
    private_data = scan_results.get("private_data")
    if (
        not isinstance(private_data, Mapping)
        or tuple(private_data.get("roots", ())) != (".", "dist", "var")
        or private_data.get("findings") != 0
    ):
        raise ValueError("security evidence incomplete")
    if scan_results.get("secrets") != {"findings": 0, "scope": "all_reachable_history"}:
        raise ValueError("security evidence incomplete")
    vulnerabilities = scan_results.get("vulnerabilities")
    if (
        not isinstance(vulnerabilities, Mapping)
        or vulnerabilities.get("critical") != 0
        or vulnerabilities.get("high") != 0
    ):
        raise ValueError("security evidence incomplete")
    if payload.get("history_scan") != {"scope": "all_reachable_history", "clean": True}:
        raise ValueError("security evidence incomplete")
    sboms = payload.get("sboms")
    if (
        not isinstance(sboms, Mapping)
        or not isinstance(sboms.get("python"), Sequence)
        or not isinstance(sboms.get("npm"), Sequence)
        or len(sboms["python"]) == 0
        or len(sboms["npm"]) == 0
    ):
        raise ValueError("security evidence incomplete")
    licenses = payload.get("licenses")
    if not isinstance(licenses, Mapping) or tuple(licenses.get("denied", ())) != ():
        raise ValueError("security evidence incomplete")
    target_hashes = payload.get("target_receipt_hashes")
    if not isinstance(target_hashes, Mapping) or set(target_hashes) != REQUIRED_TARGET_HASH_KEYS:
        raise ValueError("security evidence incomplete")
    for value in target_hashes.values():
        _require_digest(value, "security evidence binding")
    artifacts = payload.get("artifacts")
    if not isinstance(artifacts, Sequence) or isinstance(artifacts, (str, bytes)):
        raise ValueError("security evidence incomplete")
    roles: list[str] = []
    paths: set[str] = set()
    artifact_by_role: dict[str, Mapping[str, Any]] = {}
    for item in artifacts:
        if not isinstance(item, Mapping):
            raise ValueError("security evidence incomplete")
        role = item.get("role")
        if type(role) is not str:
            raise ValueError("security evidence incomplete")
        roles.append(role)
        artifact_by_role[role] = item
        path = _safe_artifact_path(item.get("path"))
        if path in paths:
            raise ValueError("security evidence binding")
        paths.add(path)
        _require_digest(item.get("sha256"), "security evidence binding")
        if type(item.get("size")) is not int or item["size"] < 0:
            raise ValueError("security evidence binding")
    if set(roles) != REQUIRED_SECURITY_ARTIFACT_ROLES or len(roles) != len(set(roles)):
        raise ValueError("security evidence incomplete")
    qualification_sha = _require_digest(
        payload.get("qualification_manifest_sha256"), "security evidence binding"
    )
    if (
        expected_qualification_manifest_sha256 is not None
        and qualification_sha != expected_qualification_manifest_sha256
    ):
        raise ValueError("security evidence binding")
    if artifact_by_role["qualification_manifest"]["sha256"] != qualification_sha:
        raise ValueError("security evidence binding")
    _require_digest(payload.get("model_manifest_sha256"), "security evidence binding")
    reproduction = payload.get("reproducibility")
    if (
        not isinstance(reproduction, Mapping)
        or reproduction.get("build_count") != 2
        or reproduction.get("identical") is not True
    ):
        raise ValueError("security evidence incomplete")
    _require_digest(reproduction.get("manifest_sha256"), "security evidence binding")
    _validate_collection_brackets(payload.get("target_collection_brackets"), target_hashes)
    return payload


def verify_security_evidence(
    envelope: SignedEvidence | Mapping[str, Any],
    schema: Mapping[str, Any],
    registry: SignerRegistry,
    *,
    expected_version: str,
    expected_commit: str,
    now: Any,
    expected_qualification_manifest_sha256: str | None = None,
) -> Mapping[str, Any]:
    payload = open_signed_evidence(envelope, schema, registry, "security", now)
    return verify_security_evidence_payload(
        payload,
        expected_version=expected_version,
        expected_commit=expected_commit,
        expected_qualification_manifest_sha256=expected_qualification_manifest_sha256,
    )


def verify_signed_payload(
    *,
    envelope_path: Path,
    schema_path: Path,
    registry_path: Path,
    purpose: str,
    now: Any,
    registry_schema_path: Path | None = None,
    expected_version: str | None = None,
    expected_commit: str | None = None,
    expected_qualification_manifest_sha256: str | None = None,
) -> Mapping[str, Any]:
    envelope = parse_signed_evidence(
        read_stable_bytes(envelope_path, max_bytes=MAX_SIGNED_EVIDENCE_BYTES)
    )
    registry_schema = registry_schema_path or schema_path.parent / "evidence-signers-v1.schema.json"
    registry = SignerRegistry.load(registry_schema, registry_path)
    schema = parse_control_json(schema_path, max_bytes=524_288, require_canonical=False)
    if purpose == "security":
        if expected_version is None or expected_commit is None:
            raise ValueError("security evidence expected version and commit required")
        return verify_security_evidence(
            envelope,
            schema,
            registry,
            expected_version=expected_version,
            expected_commit=expected_commit,
            expected_qualification_manifest_sha256=expected_qualification_manifest_sha256,
            now=now,
        )
    return open_signed_evidence(envelope, schema, registry, purpose, now)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify Tuntun release evidence policy and envelopes"
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    schemas = subcommands.add_parser("check-schemas")
    schemas.add_argument("--schema-root", type=Path, required=True)
    schemas.add_argument("--registry", type=Path, required=True)
    tools = subcommands.add_parser("check-tool-versions")
    tools.add_argument("--tool-versions", type=Path, default=Path("security/tool-versions-v1.json"))
    licenses = subcommands.add_parser("check-license-policy")
    licenses.add_argument("--policy", type=Path, default=Path("security/license-policy-v1.yaml"))
    verify = subcommands.add_parser("verify")
    verify.add_argument("--envelope", type=Path, required=True)
    verify.add_argument("--schema", type=Path, required=True)
    verify.add_argument("--registry", type=Path, required=True)
    verify.add_argument("--purpose", required=True)
    verify.add_argument("--version")
    verify.add_argument("--commit")
    verify.add_argument("--qualification-manifest-sha256")
    return parser


def _build_ceremony_verify_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify a signed Tuntun release evidence envelope"
    )
    parser.add_argument("envelope", type=Path)
    parser.add_argument("--schema", type=Path, required=True)
    parser.add_argument("--signer-registry", type=Path, required=True)
    parser.add_argument("--signer-registry-schema", type=Path, required=True)
    parser.add_argument("--expected-purpose", required=True)
    parser.add_argument("--version")
    parser.add_argument("--commit")
    parser.add_argument("--qualification-manifest-sha256")
    return parser


def _verify_from_arguments(arguments: Any, *, command: str) -> None:
    from datetime import UTC, datetime

    registry_path = getattr(arguments, "registry", None) or arguments.signer_registry
    purpose = getattr(arguments, "purpose", None) or arguments.expected_purpose
    verify_signed_payload(
        envelope_path=arguments.envelope,
        schema_path=arguments.schema,
        registry_path=registry_path,
        registry_schema_path=getattr(arguments, "signer_registry_schema", None),
        purpose=purpose,
        now=datetime.now(UTC),
        expected_version=arguments.version,
        expected_commit=arguments.commit,
        expected_qualification_manifest_sha256=arguments.qualification_manifest_sha256,
    )
    print(f"release evidence {command}: PASS")


def main(argv: Iterable[str] | None = None) -> int:
    raw_arguments = tuple(argv) if argv is not None else tuple(sys.argv[1:])
    subcommands = {"check-schemas", "check-tool-versions", "check-license-policy", "verify"}
    if raw_arguments and raw_arguments[0] not in subcommands:
        _verify_from_arguments(
            _build_ceremony_verify_parser().parse_args(raw_arguments),
            command="verify",
        )
        return 0
    arguments = _build_parser().parse_args(raw_arguments if argv is not None else None)
    if arguments.command == "check-schemas":
        check_schemas(arguments.schema_root, arguments.registry)
    elif arguments.command == "check-tool-versions":
        check_tool_versions(arguments.tool_versions)
    elif arguments.command == "check-license-policy":
        check_license_policy(arguments.policy)
    elif arguments.command == "verify":
        _verify_from_arguments(arguments, command="verify")
        return 0
    else:
        raise AssertionError(arguments.command)
    print(f"release evidence {arguments.command}: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
