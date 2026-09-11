"""Reopen the complete pre-P1R0 release evidence set."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from importlib import import_module
from pathlib import Path
from types import MappingProxyType
from typing import Any, Protocol, cast

from scripts.evidence import (
    MAX_SIGNED_EVIDENCE_BYTES,
    SignerRegistry,
    canonical,
    parse_signed_evidence,
    read_stable_bytes,
)
from scripts.record_family_stage import (
    FamilyConsentReceiptVerifier,
    FamilyReviewReceiptVerifier,
    verify_trial,
)
from scripts.run_acceptance import (
    CANDIDATE_BINDING_KEYS,
    EXPECTED_EVIDENCE_HASH_KEYS,
    PRODUCTION_EVIDENCE_KEYS,
    AcceptanceArtifactRoots,
    EvidenceVerifier,
    parse_acceptance_report_bytes,
    verify_acceptance_report,
)
from scripts.verify_release_evidence import verify_security_evidence

_PATH_ROLES = frozenset({"security", "acceptance", "soak_bundle", "family_trial"})
_SCHEMA_ROLES = frozenset(
    {
        "security",
        "soak_bundle",
        "soak_run",
        "latency_deviation",
        "family_trial",
        "family_stage",
        "family_review",
    }
)
_DIGEST_CHARS = frozenset("0123456789abcdef")
_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$")
_COMMIT = re.compile(r"^[0-9a-f]{40,64}$")


class ReleaseEvidenceError(ValueError):
    """The frozen evidence set cannot authorize a P1R0 ceremony."""


class LatencyDeviationReceiptVerifier(Protocol):
    def commitment(self, *args: Any, **kwargs: Any) -> object: ...

    def verify_owner(self, *args: Any, **kwargs: Any) -> object: ...


class _SoakDecision(Protocol):
    allowed: bool
    failures: tuple[str, ...]


def verify_soak_bundle(*args: Any, **kwargs: Any) -> _SoakDecision:
    """Resolve Task 7 lazily so Task 8 remains a strict sequential dependency."""
    task7_verify_soak_bundle = getattr(
        import_module("scripts.verify_soak_evidence"),
        "verify_soak_bundle",
        None,
    )
    if not callable(task7_verify_soak_bundle):
        raise RuntimeError("Task 7 soak verifier is unavailable")
    return cast(_SoakDecision, task7_verify_soak_bundle(*args, **kwargs))


@dataclass(frozen=True, slots=True)
class VerificationDependencies:
    acceptance_verifier: EvidenceVerifier
    expected_candidate_binding: Mapping[str, str]
    expected_acceptance_evidence_hashes: Mapping[str, str]
    acceptance_production_evidence_paths: Mapping[str, Path]
    acceptance_artifact_roots: AcceptanceArtifactRoots
    expected_acceptance_measurements_sha256: str
    latency_receipt_verifier: LatencyDeviationReceiptVerifier
    family_review_receipt_verifier: FamilyReviewReceiptVerifier
    family_consent_receipt_verifier: FamilyConsentReceiptVerifier
    expected_qualification_manifest_sha256: str | None = None

    def __post_init__(self) -> None:
        _require_methods(self.acceptance_verifier, ("verify", "purpose_for_key"), "acceptance")
        _require_methods(
            self.latency_receipt_verifier,
            ("commitment", "verify_owner"),
            "latency receipt",
        )
        _require_methods(
            self.family_review_receipt_verifier,
            ("commitment", "verify_owner"),
            "family review receipt",
        )
        _require_methods(self.family_consent_receipt_verifier, ("verify",), "family consent")
        if type(self.acceptance_artifact_roots) is not AcceptanceArtifactRoots:
            raise TypeError("acceptance artifact roots required")
        candidate = _digest_mapping(
            self.expected_candidate_binding,
            required=frozenset(CANDIDATE_BINDING_KEYS),
            label="candidate binding",
        )
        evidence = _digest_mapping(
            self.expected_acceptance_evidence_hashes,
            required=frozenset(EXPECTED_EVIDENCE_HASH_KEYS),
            label="acceptance evidence hashes",
        )
        if not isinstance(self.acceptance_production_evidence_paths, Mapping) or set(
            self.acceptance_production_evidence_paths
        ) != set(PRODUCTION_EVIDENCE_KEYS):
            raise ValueError("acceptance production evidence paths rejected")
        production_paths: dict[str, Path] = {}
        for role in PRODUCTION_EVIDENCE_KEYS:
            path = self.acceptance_production_evidence_paths[role]
            if not isinstance(path, Path):
                raise TypeError("acceptance production evidence path rejected")
            production_paths[role] = path
        qualification = self.expected_qualification_manifest_sha256
        _digest(
            self.expected_acceptance_measurements_sha256,
            "acceptance measurements",
        )
        if qualification is not None:
            _digest(qualification, "qualification manifest")
        object.__setattr__(self, "expected_candidate_binding", MappingProxyType(candidate))
        object.__setattr__(self, "expected_acceptance_evidence_hashes", MappingProxyType(evidence))
        object.__setattr__(
            self,
            "acceptance_production_evidence_paths",
            MappingProxyType(production_paths),
        )


@dataclass(frozen=True, slots=True)
class VerifiedEvidenceSet:
    version: str
    commit: str
    evidence_hashes: Mapping[str, str]
    security: Mapping[str, Any]
    acceptance: Mapping[str, Any]
    artifact_inventory: Mapping[str, Mapping[str, Any]]
    frozen_component_hashes: Mapping[str, str]
    qualification_manifest_sha256: str


def verify_evidence_set(
    paths: Mapping[str, Path],
    schemas: Mapping[str, Mapping[str, Any]],
    registry: SignerRegistry,
    version: str,
    commit: str,
    now: datetime,
    dependencies: VerificationDependencies,
) -> VerifiedEvidenceSet:
    if (
        not isinstance(paths, Mapping)
        or set(paths) != _PATH_ROLES
        or not isinstance(schemas, Mapping)
        or not set(schemas) >= _SCHEMA_ROLES
        or type(registry) is not SignerRegistry
        or type(dependencies) is not VerificationDependencies
        or type(version) is not str
        or _VERSION.fullmatch(version) is None
        or type(commit) is not str
        or _COMMIT.fullmatch(commit) is None
        or type(now) is not datetime
        or now.tzinfo is None
        or now.utcoffset() is None
    ):
        raise ReleaseEvidenceError("release evidence context rejected")
    raw = _read_inputs(paths)
    envelopes = _parse_common_envelopes(raw)
    try:
        acceptance = parse_acceptance_report_bytes(raw["acceptance"])
        if canonical(acceptance) != raw["acceptance"]:
            raise ValueError("acceptance report is not canonical JCS")
    except (TypeError, ValueError) as error:
        raise ReleaseEvidenceError("acceptance envelope rejected") from error

    security_hash = sha256(raw["security"]).hexdigest()
    if (
        dependencies.expected_acceptance_evidence_hashes.get("security_evidence_sha256")
        != security_hash
    ):
        raise ReleaseEvidenceError("acceptance security binding rejected")
    try:
        security = verify_security_evidence(
            envelopes["security"],
            schemas["security"],
            registry,
            expected_version=version,
            expected_commit=commit,
            now=now,
            expected_qualification_manifest_sha256=(
                dependencies.expected_qualification_manifest_sha256
            ),
        )
    except (KeyError, PermissionError, RuntimeError, TypeError, ValueError) as error:
        raise ReleaseEvidenceError("security semantic gate rejected") from error

    _require_acceptance_candidate(acceptance, version, commit, security_hash, dependencies)
    try:
        acceptance_decision = verify_acceptance_report(
            acceptance,
            dependencies.acceptance_verifier,
            version=version,
            commit=commit,
            expected_security_hash=security_hash,
            expected_candidate_binding=dependencies.expected_candidate_binding,
            expected_evidence_hashes=dependencies.expected_acceptance_evidence_hashes,
            now=now,
            allow_synthetic_report=False,
            production_evidence_paths=dependencies.acceptance_production_evidence_paths,
            expected_measurements_sha256=(
                dependencies.expected_acceptance_measurements_sha256
            ),
            artifact_roots=dependencies.acceptance_artifact_roots,
        )
    except (KeyError, PermissionError, RuntimeError, TypeError, ValueError) as error:
        raise ReleaseEvidenceError("acceptance semantic gate rejected") from error
    if not acceptance_decision.allowed:
        raise ReleaseEvidenceError(
            "acceptance semantic gate rejected: " + ",".join(acceptance_decision.failures)
        )

    try:
        soak_decision = verify_soak_bundle(
            envelopes["soak_bundle"],
            schemas["soak_bundle"],
            schemas["soak_run"],
            schemas["latency_deviation"],
            registry,
            version,
            commit,
            now,
            dependencies.latency_receipt_verifier,
        )
    except (KeyError, PermissionError, RuntimeError, TypeError, ValueError) as error:
        raise ReleaseEvidenceError("soak_bundle semantic gate rejected") from error
    if not soak_decision.allowed:
        raise ReleaseEvidenceError(
            "soak_bundle semantic gate rejected: " + ",".join(soak_decision.failures)
        )

    try:
        trial_decision = verify_trial(
            envelopes["family_trial"],
            schemas,
            registry,
            version,
            commit,
            now,
            dependencies.family_review_receipt_verifier,
            dependencies.family_consent_receipt_verifier,
        )
    except (KeyError, PermissionError, RuntimeError, TypeError, ValueError) as error:
        raise ReleaseEvidenceError("family_trial semantic gate rejected") from error
    if not trial_decision.allowed:
        raise ReleaseEvidenceError(
            "family_trial semantic gate rejected: " + ",".join(trial_decision.failures)
        )

    inventory, qualification_sha = _security_inventory(security)
    frozen = _digest_mapping(
        _mapping(acceptance.get("frozen_component_hashes"), "acceptance frozen components"),
        required=frozenset(dependencies.expected_candidate_binding),
        label="acceptance frozen components",
        allow_extra=True,
    )
    for name, digest in dependencies.expected_candidate_binding.items():
        if frozen.get(name) != digest:
            raise ReleaseEvidenceError("acceptance frozen component binding rejected")

    evidence_hashes = {
        "acceptance_report_sha256": sha256(raw["acceptance"]).hexdigest(),
        "security_evidence_sha256": security_hash,
        "soak_evidence_sha256": sha256(raw["soak_bundle"]).hexdigest(),
        "family_trial_sha256": sha256(raw["family_trial"]).hexdigest(),
    }
    return VerifiedEvidenceSet(
        version=version,
        commit=commit,
        evidence_hashes=MappingProxyType(evidence_hashes),
        security=cast(Mapping[str, Any], _freeze(security)),
        acceptance=cast(Mapping[str, Any], _freeze(acceptance)),
        artifact_inventory=MappingProxyType(inventory),
        frozen_component_hashes=MappingProxyType(frozen),
        qualification_manifest_sha256=qualification_sha,
    )


def _read_inputs(paths: Mapping[str, Path]) -> dict[str, bytes]:
    raw: dict[str, bytes] = {}
    for role in sorted(_PATH_ROLES):
        path = paths[role]
        if not isinstance(path, Path):
            raise ReleaseEvidenceError(f"{role} evidence path rejected")
        limit = run_acceptance_max_bytes() if role == "acceptance" else MAX_SIGNED_EVIDENCE_BYTES
        try:
            raw[role] = read_stable_bytes(path, max_bytes=limit)
        except (OSError, TypeError, ValueError) as error:
            raise ReleaseEvidenceError(f"{role} evidence file rejected") from error
    return raw


def run_acceptance_max_bytes() -> int:
    from scripts.run_acceptance import MAX_ACCEPTANCE_REPORT_BYTES

    return MAX_ACCEPTANCE_REPORT_BYTES


def _parse_common_envelopes(raw: Mapping[str, bytes]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for role in ("security", "soak_bundle", "family_trial"):
        try:
            result[role] = parse_signed_evidence(raw[role])
        except (TypeError, ValueError) as error:
            raise ReleaseEvidenceError(f"{role} envelope rejected") from error
    return result


def _require_acceptance_candidate(
    acceptance: Mapping[str, Any],
    version: str,
    commit: str,
    security_hash: str,
    dependencies: VerificationDependencies,
) -> None:
    candidate = acceptance.get("candidate")
    if (
        acceptance.get("run_mode") != "production"
        or acceptance.get("evidence_tier") != "production_p1r0"
        or acceptance.get("security_evidence_sha256") != security_hash
        or not isinstance(candidate, Mapping)
        or candidate.get("version") != version
        or candidate.get("commit") != commit
        or candidate.get("binding_hashes") != dependencies.expected_candidate_binding
    ):
        raise ReleaseEvidenceError("acceptance candidate binding rejected")


def _security_inventory(
    security: Mapping[str, Any],
) -> tuple[dict[str, Mapping[str, Any]], str]:
    raw_artifacts = security.get("artifacts")
    if not isinstance(raw_artifacts, (list, tuple)):
        raise ReleaseEvidenceError("security artifact inventory rejected")
    inventory: dict[str, Mapping[str, Any]] = {}
    for item in raw_artifacts:
        if not isinstance(item, Mapping):
            raise ReleaseEvidenceError("security artifact inventory rejected")
        role = item.get("role")
        digest = item.get("sha256")
        if type(role) is not str or role in inventory:
            raise ReleaseEvidenceError("security duplicate artifact role rejected")
        _digest(digest, "security artifact")
        inventory[role] = cast(Mapping[str, Any], _freeze(item))
    model_sha = _digest(security.get("model_manifest_sha256"), "security model-manifest")
    if inventory.get("model_manifest", {}).get("sha256") != model_sha:
        raise ReleaseEvidenceError("security model-manifest binding rejected")
    qualification_sha = _digest(
        security.get("qualification_manifest_sha256"),
        "security qualification manifest",
    )
    if inventory.get("qualification_manifest", {}).get("sha256") != qualification_sha:
        raise ReleaseEvidenceError("security qualification binding rejected")
    return inventory, qualification_sha


def _mapping(value: object, label: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ReleaseEvidenceError(f"{label} rejected")
    return value


def _digest(value: object, label: str) -> str:
    if (
        type(value) is not str
        or len(value) != 64
        or any(character not in _DIGEST_CHARS for character in value)
    ):
        raise ReleaseEvidenceError(f"{label} digest rejected")
    return value


def _digest_mapping(
    value: Mapping[str, Any],
    *,
    required: frozenset[str],
    label: str,
    allow_extra: bool = False,
) -> dict[str, str]:
    if not isinstance(value, Mapping) or (
        not required <= set(value) if allow_extra else set(value) != required
    ):
        raise ValueError(f"{label} rejected")
    result: dict[str, str] = {}
    for key, item in value.items():
        if type(key) is not str:
            raise ValueError(f"{label} rejected")
        result[key] = _digest(item, label)
    return result


def _require_methods(value: object, names: tuple[str, ...], label: str) -> None:
    if any(not callable(getattr(value, name, None)) for name in names):
        raise TypeError(f"{label} verifier required")


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return MappingProxyType({str(key): _freeze(item) for key, item in value.items()})
    if isinstance(value, list | tuple):
        return tuple(_freeze(item) for item in value)
    return value


__all__ = [
    "ReleaseEvidenceError",
    "VerificationDependencies",
    "VerifiedEvidenceSet",
    "verify_evidence_set",
]
