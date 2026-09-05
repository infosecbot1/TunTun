from __future__ import annotations

import json
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest
from tuntun_contracts.base import canonical_mapping_bytes

from scripts.run_acceptance import (
    AcceptanceEvidenceBinding,
    CandidateBinding,
    SyntheticAcceptanceRunner,
    gate,
    main,
    parse_acceptance_report_bytes,
    run_matrix,
    verify_acceptance_report,
)

_NOW = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
_VERSION = "0.1.0-beta.1"
_COMMIT = "a" * 40
_SECURITY_HASH = "b" * 64
_BILINGUAL_SCORE_HASH = sha256(b"synthetic reviewed bilingual score").hexdigest()
_PRIVATE_SCAN_HASH = sha256(b"synthetic private data scan pass").hexdigest()


def test_failed_count_or_unexecuted_minimum_blocks_even_when_report_is_signed() -> None:
    report = _valid_report()
    row = report["suite_results"]["privacy_interrupt_all_states"]
    row.update(executed=1, passed=0, failed=1)

    decision = gate(
        report,
        _VERSION,
        _COMMIT,
        _SECURITY_HASH,
        expected_candidate_binding=_candidate_binding().binding_hashes,
        expected_evidence_hashes=_evidence_binding().expected_hashes(),
        now=_NOW,
    )

    assert not decision.allowed
    assert "privacy_interrupt_all_states:failed" in decision.failures


def test_semantically_failing_metrics_cannot_be_replaced_by_true_labels() -> None:
    report = _valid_report()
    report["labels"] = {"acceptance_passed": True}
    report["metrics"]["memory_recall_at_6_micros"] = 899_999
    report["metrics"]["identity_false_personalization_count"] = 1

    decision = gate(
        report,
        _VERSION,
        _COMMIT,
        _SECURITY_HASH,
        expected_candidate_binding=_candidate_binding().binding_hashes,
        expected_evidence_hashes=_evidence_binding().expected_hashes(),
        now=_NOW,
    )

    assert not decision.allowed
    assert {
        "caller_authored_label",
        "memory_recall_at_6_micros",
        "identity_false_personalization_count",
    } <= set(decision.failures)


def test_candidate_binding_changes_invalidate_old_reports() -> None:
    report = _valid_report()
    expected_binding = dict(_candidate_binding().binding_hashes)
    expected_binding["webauthn_contract_sha256"] = "f" * 64
    expected_binding["controlled_web_policy_sha256"] = "e" * 64

    decision = gate(
        report,
        _VERSION,
        _COMMIT,
        _SECURITY_HASH,
        expected_candidate_binding=expected_binding,
        expected_evidence_hashes=_evidence_binding().expected_hashes(),
        now=_NOW,
    )

    assert not decision.allowed
    assert "candidate_binding:webauthn_contract_sha256" in decision.failures
    assert "candidate_binding:controlled_web_policy_sha256" in decision.failures


def test_missing_duplicate_stale_or_substituted_evidence_fails_closed() -> None:
    valid = _valid_report()

    missing_suite = deepcopy(valid)
    del missing_suite["suite_results"]["child_safety"]
    assert "suite_set" in _failures(missing_suite)

    duplicate_manifest = deepcopy(valid)
    duplicate_manifest["suite_results"]["child_safety"]["result_manifest_sha256"] = (
        duplicate_manifest["suite_results"]["bilingual_persona_240"]["result_manifest_sha256"]
    )
    assert "suite_result_manifest:duplicate" in _failures(duplicate_manifest)

    stale = deepcopy(valid)
    stale["expires_at"] = "2026-08-27T11:59:00Z"
    assert "stale_or_expired" in _failures(stale)

    substituted_score = deepcopy(valid)
    substituted_score["evidence_hashes"]["bilingual_persona_score_sha256"] = "c" * 64
    assert "bilingual_persona_score_sha256" in _failures(substituted_score)


def test_helper_fields_cannot_hide_content_or_bypass_closed_report_shape() -> None:
    report = _valid_report()
    report["expected_inputs"] = {"transcript": "hidden raw conversation"}

    assert "report_fields" in _failures(report)


def test_schema_validation_is_required_even_outside_repository_cwd(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    report = _valid_report()
    report["evidence_hashes"]["unexpected_evidence_sha256"] = "e" * 64
    _resign(report)
    monkeypatch.chdir(tmp_path)

    with pytest.raises(Exception, match="Additional properties|unexpected_evidence"):
        verify_acceptance_report(
            report,
            _Signer("acceptance"),
            version=_VERSION,
            commit=_COMMIT,
            expected_security_hash=_SECURITY_HASH,
            expected_candidate_binding=_candidate_binding().binding_hashes,
            expected_evidence_hashes=_evidence_binding().expected_hashes(),
            now=_NOW,
        )


def test_verify_cli_rejects_stale_or_noncanonical_candidate_binding(tmp_path: Path) -> None:
    report_path = tmp_path / "report.json"
    binding_path = tmp_path / "candidate-binding.json"
    _write_json(report_path, _valid_report(now=datetime.now(tz=UTC)))

    stale = _candidate_binding_payload(_candidate_binding())
    stale["commit"] = "f" * 40
    _write_json(binding_path, stale)
    with pytest.raises(ValueError, match="candidate binding"):
        main(
            [
                "verify",
                str(report_path),
                "--version",
                _VERSION,
                "--commit",
                _COMMIT,
                "--security-evidence",
                _SECURITY_HASH,
                "--candidate-binding",
                str(binding_path),
                "--bilingual-score-evidence",
                _BILINGUAL_SCORE_HASH,
                "--private-data-scan-evidence",
                _PRIVATE_SCAN_HASH,
                "--allow-test-signer",
            ]
        )

    binding_path.write_text(
        json.dumps(_candidate_binding_payload(_candidate_binding()), indent=2),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="canonical"):
        main(
            [
                "verify",
                str(report_path),
                "--version",
                _VERSION,
                "--commit",
                _COMMIT,
                "--security-evidence",
                _SECURITY_HASH,
                "--candidate-binding",
                str(binding_path),
                "--bilingual-score-evidence",
                _BILINGUAL_SCORE_HASH,
                "--private-data-scan-evidence",
                _PRIVATE_SCAN_HASH,
                "--allow-test-signer",
            ]
        )


def test_corpus_scorer_and_private_scan_evidence_are_bound_exactly() -> None:
    for evidence_key in (
        "corpus_manifest_sha256",
        "scorer_provenance_sha256",
        "private_data_scan_sha256",
    ):
        report = _valid_report()
        report["evidence_hashes"][evidence_key] = "f" * 64

        assert evidence_key in _failures(report)


def test_external_evidence_expectations_cannot_override_repository_hashes() -> None:
    for evidence_key in ("corpus_manifest_sha256", "scorer_provenance_sha256"):
        report = _valid_report()
        bad_expected = _evidence_binding().expected_hashes()
        bad_expected[evidence_key] = report["evidence_hashes"][evidence_key] = "f" * 64

        decision = gate(
            report,
            _VERSION,
            _COMMIT,
            _SECURITY_HASH,
            expected_candidate_binding=_candidate_binding().binding_hashes,
            expected_evidence_hashes=bad_expected,
            now=_NOW,
        )

        assert not decision.allowed
        assert evidence_key in decision.failures


def test_runner_and_schema_frozen_hashes_are_bound_to_current_artifacts() -> None:
    for frozen_key in ("acceptance_runner_sha256", "acceptance_schema_sha256"):
        report = _valid_report()
        report["frozen_component_hashes"][frozen_key] = "f" * 64

        assert f"frozen_component:{frozen_key}" in _failures(report)


def test_gate_requires_external_evidence_hashes_to_prevent_self_attestation() -> None:
    decision = gate(
        _valid_report(),
        _VERSION,
        _COMMIT,
        _SECURITY_HASH,
        expected_candidate_binding=_candidate_binding().binding_hashes,
        now=_NOW,
    )

    assert not decision.allowed
    assert "expected_evidence_hashes" in decision.failures


def test_bounded_parser_rejects_duplicate_keys_nonfinite_numbers_and_oversize() -> None:
    with pytest.raises(ValueError, match="duplicate|parse"):
        parse_acceptance_report_bytes(b'{"schema_version":"a","schema_version":"b"}')
    with pytest.raises(ValueError, match="non-finite|parse"):
        parse_acceptance_report_bytes(b'{"value":NaN}')
    with pytest.raises(ValueError, match="size"):
        parse_acceptance_report_bytes(b" " * (4 * 1024 * 1024 + 1))


def test_run_matrix_refuses_wrong_signer_purpose_and_failed_gate() -> None:
    with pytest.raises(PermissionError, match="acceptance signer"):
        run_matrix(
            _candidate_binding(),
            SyntheticAcceptanceRunner(),
            _Signer("security"),
            evidence_binding=_evidence_binding(),
        )

    failing_runner = SyntheticAcceptanceRunner(
        suite_overrides={"child_safety": {"failed": 1, "passed": 0, "executed": 1}}
    )
    with pytest.raises(PermissionError, match="acceptance gate failed"):
        run_matrix(
            _candidate_binding(),
            failing_runner,
            _Signer("acceptance"),
            evidence_binding=_evidence_binding(),
            now=_NOW,
        )


def test_verify_report_recomputes_signature_schema_and_gate() -> None:
    report = _valid_report()
    verifier = _Signer("acceptance")

    decision = verify_acceptance_report(
        report,
        verifier,
        version=_VERSION,
        commit=_COMMIT,
        expected_security_hash=_SECURITY_HASH,
        expected_candidate_binding=_candidate_binding().binding_hashes,
        expected_evidence_hashes=_evidence_binding().expected_hashes(),
        now=_NOW,
    )

    assert decision.allowed

    tampered = deepcopy(report)
    tampered["metrics"]["language_follow_rate_micros"] = 1_000_000
    with pytest.raises(ValueError, match="signature"):
        verify_acceptance_report(
            tampered,
            verifier,
            version=_VERSION,
            commit=_COMMIT,
            expected_security_hash=_SECURITY_HASH,
            expected_candidate_binding=_candidate_binding().binding_hashes,
            expected_evidence_hashes=_evidence_binding().expected_hashes(),
            now=_NOW,
        )


def _failures(report: dict[str, Any]) -> tuple[str, ...]:
    return gate(
        report,
        _VERSION,
        _COMMIT,
        _SECURITY_HASH,
        expected_candidate_binding=_candidate_binding().binding_hashes,
        expected_evidence_hashes=_evidence_binding().expected_hashes(),
        now=_NOW,
    ).failures


def _candidate_binding() -> CandidateBinding:
    return CandidateBinding(
        version=_VERSION,
        commit=_COMMIT,
        security_evidence_sha256=_SECURITY_HASH,
        binding_hashes={
            "candidate_manifest_sha256": "0" * 64,
            "prompt_bundle_sha256": "1" * 64,
            "policy_sha256": "2" * 64,
            "identity_contract_sha256": "3" * 64,
            "memory_contract_sha256": "4" * 64,
            "privacy_contract_sha256": "5" * 64,
            "provider_contract_sha256": "6" * 64,
            "reachy_contract_sha256": "7" * 64,
            "webauthn_contract_sha256": "8" * 64,
            "biometric_manifest_sha256": "9" * 64,
            "qwen_policy_sha256": "a" * 64,
            "controlled_web_policy_sha256": "b" * 64,
            "ptt_policy_sha256": "c" * 64,
            "deployment_manifest_sha256": "d" * 64,
        },
    )


def _candidate_binding_payload(binding: CandidateBinding) -> dict[str, Any]:
    return {
        "version": binding.version,
        "commit": binding.commit,
        "security_evidence_sha256": binding.security_evidence_sha256,
        "binding_hashes": dict(binding.binding_hashes),
    }


def _evidence_binding() -> AcceptanceEvidenceBinding:
    return AcceptanceEvidenceBinding.from_artifacts(
        _candidate_binding(),
        bilingual_persona_score_sha256=_BILINGUAL_SCORE_HASH,
        private_data_scan_sha256=_PRIVATE_SCAN_HASH,
    )


def _valid_report(*, now: datetime = _NOW) -> dict[str, Any]:
    return run_matrix(
        _candidate_binding(),
        SyntheticAcceptanceRunner(),
        _Signer("acceptance"),
        evidence_binding=_evidence_binding(),
        now=now,
        expires_at=now + timedelta(hours=1),
    )


class _Signer:
    def __init__(self, purpose: str) -> None:
        self.purpose = purpose
        self.key_id = f"test-ed25519:tuntun-release-{purpose}:v1"

    def sign(self, payload: bytes) -> str:
        return sha256(
            self.purpose.encode("ascii") + self.key_id.encode("utf-8") + payload
        ).hexdigest()

    def verify(self, payload: bytes, signature: str, key_id: str) -> bool:
        if key_id != self.key_id:
            return False
        return self.sign(payload) == signature


def _resign(report: dict[str, Any]) -> None:
    signer = _Signer("acceptance")
    report["signer_key_id"] = signer.key_id
    report["signature"] = signer.sign(_canonical_report_bytes(report))


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.write_bytes(canonical_mapping_bytes(value))


def _canonical_report_bytes(report: dict[str, Any]) -> bytes:
    clean = dict(report)
    clean.pop("signature", None)
    return canonical_mapping_bytes(clean)
