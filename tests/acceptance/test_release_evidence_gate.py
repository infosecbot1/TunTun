from __future__ import annotations

import base64
import json
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from scripts import run_acceptance
from scripts.evidence import ProtectedEvidenceHeader, SignedEvidence, canonical
from scripts.record_family_stage import TrialDecision
from scripts.release_evidence_gate import (
    ReleaseEvidenceError,
    VerificationDependencies,
    VerifiedEvidenceSet,
    verify_evidence_set,
)
from scripts.run_acceptance import AcceptanceDecision

ROOT = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 9, 11, 8, 0, tzinfo=UTC)
VERSION = "0.1.0-beta.1"
COMMIT = "a" * 40
MODEL_SHA = "b" * 64
QUALIFICATION_SHA = "c" * 64
BINDINGS = {
    name: f"{index:x}" * 64 for index, name in enumerate(run_acceptance.CANDIDATE_BINDING_KEYS)
}
ACCEPTANCE_HASHES = {
    "security_evidence_sha256": "0" * 64,
    "bilingual_persona_score_sha256": "1" * 64,
    "corpus_manifest_sha256": "3" * 64,
    "scorer_provenance_sha256": "4" * 64,
    "private_data_scan_sha256": "5" * 64,
}


class _AcceptanceVerifier:
    def verify(self, payload: bytes, signature: str, key_id: str) -> bool:
        del payload, signature, key_id
        return True

    def purpose_for_key(self, key_id: str) -> str | None:
        del key_id
        return "acceptance.production"


class _Receipts:
    def commitment(self, *args: Any, **kwargs: Any) -> object:
        del args, kwargs
        return object()

    def verify_owner(self, *args: Any, **kwargs: Any) -> object:
        del args, kwargs
        return object()

    def verify(self, *args: Any, **kwargs: Any) -> None:
        del args, kwargs


def test_production_acceptance_has_no_downstream_release_hash_cycle() -> None:
    expected = {
        "bilingual_persona_score_sha256",
        "private_data_scan_sha256",
        "hardware_evidence_sha256",
        "live_provider_evidence_sha256",
    }
    schema = json.loads((ROOT / "evals/reports/acceptance-report-v1.schema.json").read_text())
    required = set(
        schema["allOf"][1]["then"]["properties"]["production_evidence"]["properties"]["hashes"][
            "required"
        ]
    )

    assert set(run_acceptance.PRODUCTION_EVIDENCE_KEYS) == expected
    assert required == expected
    assert {
        "security_evidence_sha256",
        "household_trial_evidence_sha256",
        "elapsed_soak_evidence_sha256",
        "p1r0_approval_sha256",
    }.isdisjoint(schema["properties"]["production_evidence"]["properties"]["hashes"]["properties"])


def test_verified_evidence_set_hashes_exact_complete_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths, schemas, dependencies, raw = _fixture(tmp_path, monkeypatch)

    result = verify_evidence_set(
        paths,
        schemas,
        _registry_placeholder(),
        VERSION,
        COMMIT,
        NOW,
        dependencies,
    )

    assert isinstance(result, VerifiedEvidenceSet)
    assert result.version == VERSION
    assert result.commit == COMMIT
    assert dict(result.evidence_hashes) == {
        "acceptance_report_sha256": sha256(raw["acceptance"]).hexdigest(),
        "security_evidence_sha256": sha256(raw["security"]).hexdigest(),
        "soak_evidence_sha256": sha256(raw["soak_bundle"]).hexdigest(),
        "family_trial_sha256": sha256(raw["family_trial"]).hexdigest(),
    }
    assert result.qualification_manifest_sha256 == QUALIFICATION_SHA
    assert result.artifact_inventory["model_manifest"]["sha256"] == MODEL_SHA


def test_release_evidence_gate_accepts_hash_agile_commit_identifier(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commit = "a" * 64
    paths, schemas, dependencies, _ = _fixture(tmp_path, monkeypatch, commit=commit)

    result = verify_evidence_set(
        paths,
        schemas,
        _registry_placeholder(),
        VERSION,
        commit,
        NOW,
        dependencies,
    )

    assert result.commit == commit


@pytest.mark.parametrize("role", ("security", "acceptance", "soak_bundle", "family_trial"))
def test_every_semantically_failing_role_blocks(
    role: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    paths, schemas, dependencies, _ = _fixture(tmp_path, monkeypatch, failing_role=role)

    with pytest.raises(ReleaseEvidenceError, match=role):
        verify_evidence_set(
            paths,
            schemas,
            _registry_placeholder(),
            VERSION,
            COMMIT,
            NOW,
            dependencies,
        )


def test_synthetic_acceptance_cannot_authorize_p1r0(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths, schemas, dependencies, _ = _fixture(
        tmp_path,
        monkeypatch,
        acceptance_mode="synthetic",
    )

    with pytest.raises(ReleaseEvidenceError, match="acceptance"):
        verify_evidence_set(
            paths,
            schemas,
            _registry_placeholder(),
            VERSION,
            COMMIT,
            NOW,
            dependencies,
        )


def test_security_model_manifest_must_match_signed_inventory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths, schemas, dependencies, _ = _fixture(
        tmp_path,
        monkeypatch,
        model_inventory_sha="e" * 64,
    )

    with pytest.raises(ReleaseEvidenceError, match="security model-manifest"):
        verify_evidence_set(
            paths,
            schemas,
            _registry_placeholder(),
            VERSION,
            COMMIT,
            NOW,
            dependencies,
        )


def test_noncanonical_or_role_aliased_inputs_are_rejected_before_verification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths, schemas, dependencies, raw = _fixture(tmp_path, monkeypatch)
    paths["family_trial"].write_bytes(raw["family_trial"] + b"\n")
    paths["soak_bundle"].unlink()
    paths["soak_bundle"].symlink_to(paths["security"])

    with pytest.raises(ReleaseEvidenceError):
        verify_evidence_set(
            paths,
            schemas,
            _registry_placeholder(),
            VERSION,
            COMMIT,
            NOW,
            dependencies,
        )


def _fixture(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    failing_role: str | None = None,
    acceptance_mode: str = "production",
    model_inventory_sha: str = MODEL_SHA,
    commit: str = COMMIT,
) -> tuple[
    dict[str, Path],
    dict[str, dict[str, Any]],
    VerificationDependencies,
    dict[str, bytes],
]:
    from scripts import release_evidence_gate as gate_module

    paths = {
        role: tmp_path / f"{role}.json"
        for role in ("security", "acceptance", "soak_bundle", "family_trial")
    }
    raw = {
        "security": _signed_bytes("security"),
        "soak_bundle": _signed_bytes("soak_bundle"),
        "family_trial": _signed_bytes("family_trial"),
    }
    security_hash = sha256(raw["security"]).hexdigest()
    acceptance = {
        "run_mode": acceptance_mode,
        "evidence_tier": "production_p1r0",
        "candidate": {
            "version": VERSION,
            "commit": commit,
            "binding_hashes": BINDINGS,
        },
        "security_evidence_sha256": security_hash,
        "frozen_component_hashes": BINDINGS,
        "signature": "signed",
    }
    raw["acceptance"] = canonical(acceptance)
    for role, path in paths.items():
        path.write_bytes(raw[role])

    security_payload = {
        "candidate_version": VERSION,
        "commit": commit,
        "model_manifest_sha256": MODEL_SHA,
        "qualification_manifest_sha256": QUALIFICATION_SHA,
        "artifacts": [
            {"role": "model_manifest", "sha256": model_inventory_sha},
            {"role": "qualification_manifest", "sha256": QUALIFICATION_SHA},
        ],
    }

    def verify_security(*args: Any, **kwargs: Any) -> dict[str, Any]:
        del args, kwargs
        if failing_role == "security":
            raise ValueError("failed security semantics")
        return security_payload

    def verify_acceptance(*args: Any, **kwargs: Any) -> AcceptanceDecision:
        del args, kwargs
        if failing_role == "acceptance":
            return AcceptanceDecision(False, ("memory_recall_at_6_micros",))
        return AcceptanceDecision(True, ())

    def verify_soak(*args: Any, **kwargs: Any) -> TrialDecision:
        del args, kwargs
        if failing_role == "soak_bundle":
            return TrialDecision(False, ("representative_noise_8h:stop_privacy_p95_ms",))
        return TrialDecision(True, ())

    def verify_trial(*args: Any, **kwargs: Any) -> TrialDecision:
        del args, kwargs
        if failing_role == "family_trial":
            return TrialDecision(False, ("owner_stage:privacy_or_safety",))
        return TrialDecision(True, ())

    monkeypatch.setattr(gate_module, "verify_security_evidence", verify_security)
    monkeypatch.setattr(gate_module, "verify_acceptance_report", verify_acceptance)
    monkeypatch.setattr(gate_module, "verify_soak_bundle", verify_soak)
    monkeypatch.setattr(gate_module, "verify_trial", verify_trial)

    schemas = {
        role: {}
        for role in (
            "security",
            "soak_bundle",
            "soak_run",
            "latency_deviation",
            "family_trial",
            "family_stage",
            "family_review",
        )
    }
    subordinate_paths = {
        role: tmp_path / f"subordinate-{role}.json"
        for role in run_acceptance.PRODUCTION_EVIDENCE_KEYS
    }
    dependencies = VerificationDependencies(
        acceptance_verifier=_AcceptanceVerifier(),
        expected_candidate_binding=BINDINGS,
        expected_acceptance_evidence_hashes={
            **ACCEPTANCE_HASHES,
            "security_evidence_sha256": security_hash,
        },
        acceptance_production_evidence_paths=subordinate_paths,
        acceptance_artifact_roots=run_acceptance.AcceptanceArtifactRoots(
            evidence_roots=(tmp_path,), output_roots=(tmp_path,)
        ),
        expected_acceptance_measurements_sha256="6" * 64,
        latency_receipt_verifier=_Receipts(),
        family_review_receipt_verifier=_Receipts(),
        family_consent_receipt_verifier=_Receipts(),
        expected_qualification_manifest_sha256=QUALIFICATION_SHA,
    )
    return paths, schemas, dependencies, raw


def _signed_bytes(purpose: str) -> bytes:
    envelope = SignedEvidence(
        protected=ProtectedEvidenceHeader(
            key_id=f"{purpose}-key-v1",
            purpose=purpose,
            signed_at=NOW,
        ),
        payload={},
        signature_b64=base64.b64encode(b"x" * 64).decode("ascii"),
    )
    return canonical(envelope.model_dump(mode="json"))


def _registry_placeholder() -> Any:
    from scripts.evidence import SignerRegistry

    return SignerRegistry({})
