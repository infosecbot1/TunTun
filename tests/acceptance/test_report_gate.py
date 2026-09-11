from __future__ import annotations

import json
import os
from collections.abc import Mapping
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest
from tuntun_contracts.base import canonical_mapping_bytes

from scripts import run_acceptance as acceptance
from scripts.run_acceptance import (
    AcceptanceEvidenceBinding,
    CandidateBinding,
    SyntheticAcceptanceRunner,
    build_production_acceptance_report,
    gate,
    load_production_acceptance_measurements,
    main,
    parse_acceptance_report_bytes,
    run_matrix,
    verify_acceptance_report,
)

_NOW = datetime(2026, 8, 27, 12, 0, tzinfo=UTC)
_VERSION = "0.1.0-beta.1"
_COMMIT = "a" * 40
_SECURITY_HASH = "b" * 64
_BILINGUAL_SCORE_HASH = sha256(b"synthetic fixture bilingual score").hexdigest()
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


def test_synthetic_report_declares_development_tier_and_distinct_signer_domain() -> None:
    report = _valid_report()

    assert report["run_mode"] == "synthetic"
    assert report["evidence_tier"] == "synthetic_development"
    assert report["production_evidence"] == {"state": "not_applicable_synthetic", "hashes": {}}
    assert report["signing_purpose"] == acceptance.SYNTHETIC_SIGNER_PURPOSE
    assert str(report["signer_key_id"]).startswith("test-ed25519:tuntun-dev-acceptance-synthetic")


def test_legacy_acceptance_purpose_cannot_sign_synthetic_report() -> None:
    with pytest.raises(PermissionError, match="synthetic acceptance signer"):
        run_matrix(
            _candidate_binding(),
            SyntheticAcceptanceRunner(),
            _Signer("acceptance"),
            evidence_binding=_evidence_binding(),
            now=_NOW,
        )


def test_synthetic_report_cannot_authorize_production_go_without_explicit_test_opt_in() -> None:
    report = _valid_report()
    verifier = _Signer(acceptance.SYNTHETIC_SIGNER_PURPOSE)

    with pytest.raises(
        PermissionError,
        match="synthetic acceptance report cannot authorize production",
    ):
        verify_acceptance_report(
            report,
            verifier,
            version=_VERSION,
            commit=_COMMIT,
            expected_security_hash=_SECURITY_HASH,
            expected_candidate_binding=_candidate_binding().binding_hashes,
            expected_evidence_hashes=_evidence_binding().expected_hashes(),
            now=_NOW,
        )

    decision = verify_acceptance_report(
        report,
        verifier,
        version=_VERSION,
        commit=_COMMIT,
        expected_security_hash=_SECURITY_HASH,
        expected_candidate_binding=_candidate_binding().binding_hashes,
        expected_evidence_hashes=_evidence_binding().expected_hashes(),
        now=_NOW,
        allow_synthetic_report=True,
    )
    assert decision.allowed


def test_production_verification_rejects_hash_only_subordinate_evidence() -> None:
    report = _production_shaped_report(
        production_hashes={role: "e" * 64 for role in acceptance.PRODUCTION_EVIDENCE_KEYS}
    )

    with pytest.raises(PermissionError, match="signed subordinate evidence"):
        verify_acceptance_report(
            report,
            _SignerRegistry(),
            version=_VERSION,
            commit=_COMMIT,
            expected_security_hash=_SECURITY_HASH,
            expected_candidate_binding=_candidate_binding().binding_hashes,
            expected_evidence_hashes=_evidence_binding().expected_hashes(),
            now=_NOW,
            production_evidence_paths={
                role: "e" * 64 for role in acceptance.PRODUCTION_EVIDENCE_KEYS
            },
            expected_measurements_sha256="d" * 64,
        )


def test_production_report_accepts_four_signed_subordinates_and_independent_security(
    tmp_path: Path,
) -> None:
    evidence_paths = _production_evidence_files(tmp_path)
    production_hashes = {
        role: acceptance.acceptance_artifact_sha256(path, roots=(tmp_path,))
        for role, path in evidence_paths.items()
    }
    report = _production_shaped_report(production_hashes=production_hashes)

    decision = verify_acceptance_report(
        report,
        _SignerRegistry(),
        version=_VERSION,
        commit=_COMMIT,
        expected_security_hash=_SECURITY_HASH,
        expected_candidate_binding=_candidate_binding().binding_hashes,
        expected_evidence_hashes={
            **_evidence_binding().expected_hashes(),
            "security_evidence_sha256": _SECURITY_HASH,
            "bilingual_persona_score_sha256": production_hashes["bilingual_persona_score_sha256"],
            "private_data_scan_sha256": production_hashes["private_data_scan_sha256"],
        },
        now=_NOW,
        production_evidence_paths=evidence_paths,
        expected_measurements_sha256="d" * 64,
        artifact_roots=acceptance.AcceptanceArtifactRoots(
            evidence_roots=(tmp_path,),
            output_roots=(tmp_path,),
        ),
    )

    assert decision.allowed, decision.failures


def test_production_verification_hashes_and_parses_each_subordinate_from_one_read(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    evidence_paths = _production_evidence_files(tmp_path)
    production_hashes = {
        role: acceptance.acceptance_artifact_sha256(path, roots=(tmp_path,))
        for role, path in evidence_paths.items()
    }
    report = _production_shaped_report(production_hashes=production_hashes)
    original_read = acceptance._read_acceptance_artifact_bytes
    read_counts = {path: 0 for path in evidence_paths.values()}

    def _counting_read(path: Path, **kwargs: Any) -> bytes:
        if path in read_counts:
            read_counts[path] += 1
        return original_read(path, **kwargs)

    monkeypatch.setattr(acceptance, "_read_acceptance_artifact_bytes", _counting_read)

    decision = verify_acceptance_report(
        report,
        _SignerRegistry(),
        version=_VERSION,
        commit=_COMMIT,
        expected_security_hash=_SECURITY_HASH,
        expected_candidate_binding=_candidate_binding().binding_hashes,
        expected_evidence_hashes={
            **_evidence_binding().expected_hashes(),
            "bilingual_persona_score_sha256": production_hashes["bilingual_persona_score_sha256"],
            "private_data_scan_sha256": production_hashes["private_data_scan_sha256"],
        },
        now=_NOW,
        production_evidence_paths=evidence_paths,
        expected_measurements_sha256="d" * 64,
        artifact_roots=acceptance.AcceptanceArtifactRoots(
            evidence_roots=(tmp_path,),
            output_roots=(tmp_path,),
        ),
    )

    assert decision.allowed, decision.failures
    assert set(read_counts.values()) == {1}


def test_production_matrix_builder_uses_measured_runner_and_self_consistent_evidence(
    tmp_path: Path,
) -> None:
    evidence_paths = _production_evidence_files(tmp_path)
    production_hashes = {
        role: acceptance.acceptance_artifact_sha256(path, roots=(tmp_path,))
        for role, path in evidence_paths.items()
    }
    evidence_binding = AcceptanceEvidenceBinding.from_artifacts(
        _candidate_binding(),
        bilingual_persona_score_sha256=production_hashes["bilingual_persona_score_sha256"],
        private_data_scan_sha256=production_hashes["private_data_scan_sha256"],
    )
    measurements_path = tmp_path / "production-measurements.json"
    measurements_path.write_bytes(canonical_mapping_bytes(_measurement_payload()))
    measurements = load_production_acceptance_measurements(
        measurements_path,
        roots=acceptance.AcceptanceArtifactRoots(
            evidence_roots=(tmp_path,),
            output_roots=(tmp_path,),
        ),
        now=_NOW,
    )

    report = build_production_acceptance_report(
        candidate=_candidate_binding(),
        measurements=measurements,
        signer=_Signer(acceptance.PRODUCTION_SIGNER_PURPOSE),
        evidence_binding=evidence_binding,
        production_evidence_hashes=production_hashes,
        now=_NOW,
        expires_at=_NOW + timedelta(hours=1),
    )

    assert report["run_mode"] == "production"
    assert report["evidence_tier"] == "production_p1r0"
    assert (
        report["frozen_component_hashes"]["acceptance_measurements_sha256"]
        == sha256(measurements_path.read_bytes()).hexdigest()
    )
    decision = verify_acceptance_report(
        report,
        _SignerRegistry(),
        version=_VERSION,
        commit=_COMMIT,
        expected_security_hash=_SECURITY_HASH,
        expected_candidate_binding=_candidate_binding().binding_hashes,
        expected_evidence_hashes=evidence_binding.expected_hashes(),
        now=_NOW,
        production_evidence_paths=evidence_paths,
        expected_measurements_sha256=measurements.measurements_sha256,
        artifact_roots=acceptance.AcceptanceArtifactRoots(
            evidence_roots=(tmp_path,),
            output_roots=(tmp_path,),
        ),
    )
    assert decision.allowed, decision.failures

    for expected in (None, "e" * 64):
        with pytest.raises(PermissionError, match="production acceptance measurements"):
            verify_acceptance_report(
                report,
                _SignerRegistry(),
                version=_VERSION,
                commit=_COMMIT,
                expected_security_hash=_SECURITY_HASH,
                expected_candidate_binding=_candidate_binding().binding_hashes,
                expected_evidence_hashes=evidence_binding.expected_hashes(),
                expected_measurements_sha256=expected,
                now=_NOW,
                production_evidence_paths=evidence_paths,
                artifact_roots=acceptance.AcceptanceArtifactRoots(
                    evidence_roots=(tmp_path,),
                    output_roots=(tmp_path,),
                ),
            )


def test_production_matrix_builder_rejects_synthetic_runner() -> None:
    with pytest.raises(TypeError, match="concrete production acceptance measurements"):
        build_production_acceptance_report(
            candidate=_candidate_binding(),
            measurements=_MeasuredRunner(),  # type: ignore[arg-type]
            signer=_Signer(acceptance.PRODUCTION_SIGNER_PURPOSE),
            evidence_binding=_evidence_binding(),
            production_evidence_hashes={
                role: "e" * 64 for role in acceptance.PRODUCTION_EVIDENCE_KEYS
            },
            now=_NOW,
        )


def test_file_measured_acceptance_runner_loads_canonical_candidate_bound_results(
    tmp_path: Path,
) -> None:
    path = tmp_path / "production-measurements.json"
    payload = _measurement_payload()
    path.write_bytes(canonical_mapping_bytes(payload))

    measurements = load_production_acceptance_measurements(
        path,
        roots=acceptance.AcceptanceArtifactRoots(
            evidence_roots=(tmp_path,),
            output_roots=(tmp_path,),
        ),
        now=_NOW,
    )

    assert measurements.measurements_sha256 == sha256(path.read_bytes()).hexdigest()
    assert measurements.candidate == _candidate_binding()
    suites = measurements.suite_results
    metrics = measurements.metrics
    assert set(suites) == set(acceptance.ACCEPTANCE_SUITE_MINIMUMS)
    assert suites["bilingual_persona_240"].executed == 240
    assert metrics["language_follow_rate_micros"] >= 950_000


@pytest.mark.parametrize(
    ("mutation", "reason"),
    (
        ("noncanonical", "canonical"),
        ("pass_label", "fields"),
        ("wrong_candidate", "candidate"),
        ("stale", "freshness"),
        ("failed_suite", "failed"),
    ),
)
def test_file_measured_acceptance_runner_rejects_untrusted_or_failing_results(
    tmp_path: Path,
    mutation: str,
    reason: str,
) -> None:
    payload = _measurement_payload()
    if mutation == "pass_label":
        payload["passed"] = True
    elif mutation == "wrong_candidate":
        payload["candidate_binding"]["commit"] = "f" * 40
    elif mutation == "stale":
        payload["ended_at"] = "2026-08-25T12:00:00Z"
        payload["started_at"] = "2026-08-25T11:00:00Z"
    elif mutation == "failed_suite":
        payload["suite_results"]["guest_ambiguity"].update(
            {"executed": 1, "passed": 0, "failed": 1}
        )
    path = tmp_path / "production-measurements.json"
    if mutation == "noncanonical":
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    else:
        path.write_bytes(canonical_mapping_bytes(payload))

    with pytest.raises((PermissionError, ValueError), match=reason):
        measurements = load_production_acceptance_measurements(
            path,
            roots=acceptance.AcceptanceArtifactRoots(
                evidence_roots=(tmp_path,),
                output_roots=(tmp_path,),
            ),
            now=_NOW,
        )
        if mutation == "wrong_candidate":
            build_production_acceptance_report(
                candidate=_candidate_binding(),
                measurements=measurements,
                signer=_Signer(acceptance.PRODUCTION_SIGNER_PURPOSE),
                evidence_binding=_evidence_binding(),
                production_evidence_hashes={
                    role: "e" * 64 for role in acceptance.PRODUCTION_EVIDENCE_KEYS
                },
                now=_NOW,
            )


@pytest.mark.parametrize(
    ("mutation", "reason"),
    (
        ("tier", "production evidence tier"),
        ("candidate", "candidate binding"),
        ("expired", "stale"),
        ("signature", "signature"),
        ("semantic", "hardware evidence"),
    ),
)
def test_production_subordinate_substitutions_fail_closed(
    tmp_path: Path,
    mutation: str,
    reason: str,
) -> None:
    evidence_paths = _production_evidence_files(tmp_path)
    if mutation == "tier":
        _write_signed_evidence(
            evidence_paths["hardware_evidence_sha256"],
            role="hardware_evidence_sha256",
            signer=_Signer("hardware"),
            payload=_hardware_payload(real_hardware=True),
            tier="synthetic_development",
        )
    elif mutation == "candidate":
        _write_signed_evidence(
            evidence_paths["hardware_evidence_sha256"],
            role="hardware_evidence_sha256",
            signer=_Signer("hardware"),
            payload=_hardware_payload(real_hardware=True),
            commit="f" * 40,
        )
    elif mutation == "expired":
        _write_signed_evidence(
            evidence_paths["hardware_evidence_sha256"],
            role="hardware_evidence_sha256",
            signer=_Signer("hardware"),
            payload=_hardware_payload(real_hardware=True),
            expires_at="2026-08-27T11:59:00Z",
        )
    elif mutation == "signature":
        envelope = json.loads(evidence_paths["hardware_evidence_sha256"].read_text())
        envelope["payload"]["real_hardware_evidence"] = False
        evidence_paths["hardware_evidence_sha256"].write_bytes(canonical_mapping_bytes(envelope))
    elif mutation == "semantic":
        _write_signed_evidence(
            evidence_paths["hardware_evidence_sha256"],
            role="hardware_evidence_sha256",
            signer=_Signer("hardware"),
            payload=_hardware_payload(real_hardware=False),
        )
    production_hashes = {
        role: acceptance.acceptance_artifact_sha256(path, roots=(tmp_path,))
        for role, path in evidence_paths.items()
    }
    report = _production_shaped_report(production_hashes=production_hashes)

    decision = verify_acceptance_report(
        report,
        _SignerRegistry(),
        version=_VERSION,
        commit=_COMMIT,
        expected_security_hash=_SECURITY_HASH,
        expected_candidate_binding=_candidate_binding().binding_hashes,
        expected_evidence_hashes={
            **_evidence_binding().expected_hashes(),
            "security_evidence_sha256": _SECURITY_HASH,
            "bilingual_persona_score_sha256": production_hashes["bilingual_persona_score_sha256"],
            "private_data_scan_sha256": production_hashes["private_data_scan_sha256"],
        },
        now=_NOW,
        production_evidence_paths=evidence_paths,
        expected_measurements_sha256="d" * 64,
        artifact_roots=acceptance.AcceptanceArtifactRoots(
            evidence_roots=(tmp_path,),
            output_roots=(tmp_path,),
        ),
    )

    assert not decision.allowed
    assert any(reason in failure for failure in decision.failures)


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

    report = _valid_report()
    report["frozen_component_hashes"]["unreviewed_component_sha256"] = "f" * 64
    assert "frozen_component_fields" in _failures(report)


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
            _Signer(acceptance.SYNTHETIC_SIGNER_PURPOSE),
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
                "--artifact-root",
                str(tmp_path),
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
                "--artifact-root",
                str(tmp_path),
                "--allow-test-signer",
            ]
        )


def test_production_run_cli_uses_only_closed_composition_and_self_verifies(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    from scripts import release_ceremony_composition

    now = datetime.now(UTC)
    evidence_paths = _production_evidence_files(
        tmp_path,
        issued_at=now - timedelta(minutes=2),
        expires_at=now + timedelta(minutes=30),
    )
    production_hashes = {
        role: acceptance.acceptance_artifact_sha256(path, roots=(tmp_path,))
        for role, path in evidence_paths.items()
    }
    measurement_payload = _measurement_payload()
    measurement_payload["started_at"] = (
        (now - timedelta(minutes=3)).isoformat().replace("+00:00", "Z")
    )
    measurement_payload["ended_at"] = (
        (now - timedelta(minutes=1)).isoformat().replace("+00:00", "Z")
    )
    measurement_path = tmp_path / "production-measurements.json"
    measurement_path.write_bytes(canonical_mapping_bytes(measurement_payload))
    roots = acceptance.AcceptanceArtifactRoots(
        evidence_roots=(tmp_path,),
        output_roots=(tmp_path,),
    )
    measurements = load_production_acceptance_measurements(
        measurement_path,
        roots=roots,
        now=now,
    )
    evidence_binding = AcceptanceEvidenceBinding.from_artifacts(
        _candidate_binding(),
        bilingual_persona_score_sha256=production_hashes["bilingual_persona_score_sha256"],
        private_data_scan_sha256=production_hashes["private_data_scan_sha256"],
    )
    inputs = acceptance.ProductionAcceptanceInputs(
        candidate=_candidate_binding(),
        measurements=measurements,
        signer=_Signer(acceptance.PRODUCTION_SIGNER_PURPOSE),
        verifier=_SignerRegistry(),
        evidence_binding=evidence_binding,
        production_evidence_paths=evidence_paths,
        production_evidence_hashes=production_hashes,
        artifact_roots=roots,
    )

    class _Composition:
        closed = False

        def production_acceptance_inputs(
            self,
            *,
            current_candidate: tuple[str, str],
            now: datetime,
            signer_service: str,
        ) -> object:
            assert current_candidate == (_VERSION, _COMMIT)
            assert now.tzinfo is not None
            assert signer_service == "tuntun.release.acceptance"
            return inputs

        def close(self) -> None:
            self.closed = True

    composition = _Composition()
    config_path = tmp_path / "release-composition.json"
    config_path.write_bytes(b"{}")
    monkeypatch.setenv(acceptance.COMPOSITION_CONFIG_ENV, str(config_path))
    monkeypatch.setattr(
        release_ceremony_composition,
        "load_release_ceremony_composition",
        lambda path: composition,
    )
    output_path = tmp_path / "production-report.json"

    assert (
        main(
            [
                "run",
                "--mode",
                "production",
                "--version",
                _VERSION,
                "--commit",
                _COMMIT,
                "--signer-service",
                "tuntun.release.acceptance",
                "--output",
                str(output_path),
            ]
        )
        == 0
    )
    report = parse_acceptance_report_bytes(output_path.read_bytes())
    assert report["run_mode"] == acceptance.PRODUCTION_RUN_MODE
    assert composition.closed

    with pytest.raises(PermissionError, match="composition-config-only"):
        main(
            [
                "run",
                "--mode",
                "production",
                "--version",
                _VERSION,
                "--commit",
                _COMMIT,
                "--signer-service",
                "tuntun.release.acceptance",
                "--candidate-binding",
                str(tmp_path / "attacker-selected.json"),
                "--output",
                str(output_path),
            ]
        )


def test_acceptance_candidate_binding_rejects_task5_security_binding_schema() -> None:
    value = _candidate_binding_payload(_candidate_binding())
    value["schema_version"] = "tuntun.release-candidate-binding.v1"

    with pytest.raises(ValueError, match="acceptance candidate binding schema"):
        CandidateBinding.from_mapping(value)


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
    with pytest.raises(PermissionError, match="synthetic acceptance signer"):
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
            _Signer(acceptance.SYNTHETIC_SIGNER_PURPOSE),
            evidence_binding=_evidence_binding(),
            now=_NOW,
        )


def test_verify_report_recomputes_signature_schema_and_gate() -> None:
    report = _valid_report()
    verifier = _Signer(acceptance.SYNTHETIC_SIGNER_PURPOSE)

    decision = verify_acceptance_report(
        report,
        verifier,
        version=_VERSION,
        commit=_COMMIT,
        expected_security_hash=_SECURITY_HASH,
        expected_candidate_binding=_candidate_binding().binding_hashes,
        expected_evidence_hashes=_evidence_binding().expected_hashes(),
        now=_NOW,
        allow_synthetic_report=True,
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
            allow_synthetic_report=True,
        )


def test_acceptance_artifact_io_rejects_traversal_symlink_special_oversize_and_bad_output(
    tmp_path: Path,
) -> None:
    root = tmp_path / "artifacts"
    root.mkdir(mode=0o700)
    safe = root / "safe.json"
    safe.write_bytes(b'{"ok":true}')

    assert len(acceptance.acceptance_artifact_sha256(safe, roots=(root,))) == 64

    with pytest.raises(PermissionError, match="approved artifact root"):
        acceptance.acceptance_artifact_sha256(root / ".." / "safe.json", roots=(root,))

    symlink_path = root / "linked.json"
    symlink_path.symlink_to(safe)
    with pytest.raises(PermissionError, match="unsafe"):
        acceptance.acceptance_artifact_sha256(symlink_path, roots=(root,))

    special_path = root / "directory.json"
    special_path.mkdir()
    with pytest.raises(PermissionError, match="unsafe|size"):
        acceptance.acceptance_artifact_sha256(special_path, roots=(root,))

    oversized = root / "oversized.json"
    oversized.write_bytes(b"x" * 8)
    with pytest.raises(PermissionError, match="size"):
        acceptance.acceptance_artifact_sha256(oversized, roots=(root,), max_bytes=7)

    with pytest.raises(PermissionError, match="approved output parent"):
        acceptance.write_acceptance_json(
            root / "missing" / "report.json",
            {"schema_version": "test"},
            roots=(root,),
        )

    destination = root / "linked-output.json"
    destination.symlink_to(safe)
    with pytest.raises(PermissionError, match="unsafe output"):
        acceptance.write_acceptance_json(
            destination,
            {"schema_version": "test"},
            roots=(root,),
        )


def test_acceptance_artifact_read_rejects_parent_component_swap(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    approved = tmp_path / "approved"
    parent = approved / "parent"
    replacement = approved / "replacement"
    parent.mkdir(parents=True)
    replacement.mkdir()
    target = parent / "evidence.json"
    target.write_bytes(b'{"trusted":true}')
    (replacement / target.name).write_bytes(b'{"trusted":false}')
    detached = approved / "detached"
    original_stat = os.stat
    swapped = False

    def _racing_stat(
        path: object,
        *args: object,
        dir_fd: int | None = None,
        follow_symlinks: bool = True,
        **kwargs: object,
    ) -> os.stat_result:
        nonlocal swapped
        result = original_stat(
            path,
            *args,
            dir_fd=dir_fd,
            follow_symlinks=follow_symlinks,
            **kwargs,
        )
        if path == "parent" and dir_fd is not None and not follow_symlinks and not swapped:
            parent.rename(detached)
            parent.symlink_to(replacement, target_is_directory=True)
            swapped = True
        return result

    monkeypatch.setattr(acceptance.os, "stat", _racing_stat)

    with pytest.raises(PermissionError, match="unsafe|changed"):
        acceptance.acceptance_artifact_sha256(target, roots=(approved,))


def test_acceptance_artifact_read_rejects_in_place_mutation(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    target = tmp_path / "evidence.json"
    target.write_bytes(b'{"trusted":true}')
    original_read = acceptance._read_fd

    def _mutating_read(fd: int, *, max_bytes: int, label: str) -> bytes:
        raw = original_read(fd, max_bytes=max_bytes, label=label)
        target.write_bytes(raw + b" ")
        return raw

    monkeypatch.setattr(acceptance, "_read_fd", _mutating_read)

    with pytest.raises(PermissionError, match="changed while being read"):
        acceptance._read_acceptance_artifact_bytes(
            target,
            roots=(tmp_path,),
            max_bytes=1024,
            label="evidence",
        )


def test_acceptance_output_rejects_named_parent_swap_before_replace(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    approved = tmp_path / "approved"
    parent = approved / "output"
    replacement = approved / "replacement"
    parent.mkdir(parents=True)
    replacement.mkdir()
    detached = approved / "detached"
    original_open_parent = acceptance._open_approved_parent_fd
    swapped = False

    def _swapping_open_parent(
        approved_root: Path,
        relative_parent: Path,
        *,
        label: str,
    ) -> int:
        nonlocal swapped
        parent_fd = original_open_parent(
            approved_root,
            relative_parent,
            label=label,
        )
        if relative_parent == Path("output") and not swapped:
            parent.rename(detached)
            parent.symlink_to(replacement, target_is_directory=True)
            swapped = True
        return parent_fd

    monkeypatch.setattr(acceptance, "_open_approved_parent_fd", _swapping_open_parent)

    with pytest.raises(PermissionError, match="unsafe|changed"):
        acceptance.write_acceptance_json(
            parent / "report.json",
            {"schema_version": "test"},
            roots=(approved,),
        )

    assert not (replacement / "report.json").exists()
    assert not (detached / "report.json").exists()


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
        "schema_version": "tuntun.acceptance-candidate-binding.v1",
        "version": binding.version,
        "commit": binding.commit,
        "security_evidence_sha256": binding.security_evidence_sha256,
        "binding_hashes": dict(binding.binding_hashes),
    }


def _measurement_payload() -> dict[str, Any]:
    suites, metrics = SyntheticAcceptanceRunner().run(_candidate_binding())
    return {
        "schema_version": "tuntun.acceptance-measurements.v1",
        "candidate_binding": _candidate_binding_payload(_candidate_binding()),
        "suite_results": {name: result.to_report() for name, result in suites.items()},
        "metrics": metrics,
        "severity_0_count": 0,
        "severity_1_count": 0,
        "started_at": "2026-08-27T11:00:00Z",
        "ended_at": "2026-08-27T11:59:00Z",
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
        _Signer(acceptance.SYNTHETIC_SIGNER_PURPOSE),
        evidence_binding=_evidence_binding(),
        now=now,
        expires_at=now + timedelta(hours=1),
    )


class _Signer:
    def __init__(self, purpose: str) -> None:
        self.purpose = purpose
        if purpose == acceptance.SYNTHETIC_SIGNER_PURPOSE:
            self.key_id = "test-ed25519:tuntun-dev-acceptance-synthetic:v1"
        elif purpose == acceptance.PRODUCTION_SIGNER_PURPOSE:
            self.key_id = "test-ed25519:tuntun-release-acceptance-production:v1"
        else:
            self.key_id = f"test-ed25519:tuntun-production-evidence-{purpose}:v1"

    def sign(self, payload: bytes) -> str:
        return sha256(
            self.purpose.encode("ascii") + self.key_id.encode("utf-8") + payload
        ).hexdigest()

    def verify(self, payload: bytes, signature: str, key_id: str) -> bool:
        if key_id != self.key_id:
            return False
        return self.sign(payload) == signature

    def purpose_for_key(self, key_id: str) -> str | None:
        return self.purpose if key_id == self.key_id else None


class _SignerRegistry:
    def verify(self, payload: bytes, signature: str, key_id: str) -> bool:
        purpose = self.purpose_for_key(key_id)
        return purpose is not None and _Signer(purpose).verify(payload, signature, key_id)

    def purpose_for_key(self, key_id: str) -> str | None:
        if key_id == _Signer(acceptance.PRODUCTION_SIGNER_PURPOSE).key_id:
            return acceptance.PRODUCTION_SIGNER_PURPOSE
        if key_id == _Signer(acceptance.SYNTHETIC_SIGNER_PURPOSE).key_id:
            return acceptance.SYNTHETIC_SIGNER_PURPOSE
        for purpose in acceptance.PRODUCTION_EVIDENCE_PURPOSES.values():
            if key_id == _Signer(purpose).key_id:
                return purpose
        return None


class _MeasuredRunner:
    measurements_sha256 = "d" * 64

    def run(self, candidate: CandidateBinding) -> tuple[dict[str, Any], dict[str, int]]:
        return SyntheticAcceptanceRunner().run(candidate)


def _resign(report: dict[str, Any]) -> None:
    signer = _Signer(acceptance.SYNTHETIC_SIGNER_PURPOSE)
    report["signer_key_id"] = signer.key_id
    report["signing_purpose"] = signer.purpose
    report["signature"] = signer.sign(_canonical_report_bytes(report))


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.write_bytes(canonical_mapping_bytes(value))


def _canonical_report_bytes(report: dict[str, Any]) -> bytes:
    clean = dict(report)
    clean.pop("signature", None)
    return canonical_mapping_bytes(clean)


def _production_shaped_report(*, production_hashes: Mapping[str, str]) -> dict[str, Any]:
    report = _valid_report()
    report["run_mode"] = "production"
    report["evidence_tier"] = "production_p1r0"
    report["production_evidence"] = {
        "state": "required_for_production",
        "hashes": dict(production_hashes),
    }
    report["security_evidence_sha256"] = production_hashes.get(
        "security_evidence_sha256",
        _SECURITY_HASH,
    )
    report["evidence_hashes"]["security_evidence_sha256"] = report["security_evidence_sha256"]
    report["evidence_hashes"]["bilingual_persona_score_sha256"] = production_hashes.get(
        "bilingual_persona_score_sha256",
        report["evidence_hashes"]["bilingual_persona_score_sha256"],
    )
    report["evidence_hashes"]["private_data_scan_sha256"] = production_hashes.get(
        "private_data_scan_sha256",
        report["evidence_hashes"]["private_data_scan_sha256"],
    )
    report["frozen_component_hashes"]["bilingual_persona_score_sha256"] = report["evidence_hashes"][
        "bilingual_persona_score_sha256"
    ]
    report["frozen_component_hashes"]["acceptance_measurements_sha256"] = "d" * 64
    report["frozen_component_hashes"]["acceptance_measurements_schema_sha256"] = sha256(
        acceptance.ACCEPTANCE_MEASUREMENTS_SCHEMA_PATH.read_bytes()
    ).hexdigest()
    report["signing_purpose"] = acceptance.PRODUCTION_SIGNER_PURPOSE
    signer = _Signer(acceptance.PRODUCTION_SIGNER_PURPOSE)
    report["signer_key_id"] = signer.key_id
    report["signature"] = signer.sign(_canonical_report_bytes(report))
    return report


def _production_evidence_files(
    tmp_path: Path,
    *,
    issued_at: datetime = _NOW - timedelta(minutes=5),
    expires_at: datetime = _NOW + timedelta(hours=1),
) -> dict[str, Path]:
    paths = {role: tmp_path / f"{role}.json" for role in acceptance.PRODUCTION_EVIDENCE_KEYS}
    payloads = {
        "bilingual_persona_score_sha256": {
            "language_following_micros": 950_000,
            "child_adversarial_pass_micros": 1_000_000,
            "boundary_leak_count": 0,
            "evaluator_lock_status": "provisioned",
            "corpus_review_status": "reviewed_source_corpus",
        },
        "private_data_scan_sha256": {
            "finding_count": 0,
            "explicit_roots_scanned": True,
            "complete_bounded_reads": True,
        },
        "hardware_evidence_sha256": _hardware_payload(real_hardware=True),
        "live_provider_evidence_sha256": {
            "live_provider_receipts": 1,
            "synthetic_provider_receipts": 0,
            "provider_review_current": True,
        },
        "household_trial_evidence_sha256": {
            "owner_elapsed_seconds": 172_800,
            "second_adult_elapsed_seconds": 172_800,
            "child_trial_elapsed_seconds": 3_600,
            "stage_reviews_verified": True,
        },
        "elapsed_soak_evidence_sha256": {
            "mixed_turns": 500,
            "representative_noise_elapsed_seconds": 28_800,
            "thermal_memory_elapsed_seconds": 28_800,
            "accelerated": False,
        },
        "p1r0_approval_sha256": {
            "phase_gate": "P1R0",
            "decision": "approve",
            "fresh_passkey_receipt_sha256": "9" * 64,
        },
    }
    purposes = {
        "bilingual_persona_score_sha256": "bilingual_persona_score",
        "private_data_scan_sha256": "private_data_scan",
        "hardware_evidence_sha256": "hardware",
        "live_provider_evidence_sha256": "live_provider",
        "household_trial_evidence_sha256": "household_trial",
        "elapsed_soak_evidence_sha256": "elapsed_soak",
        "p1r0_approval_sha256": "p1r0_approval",
    }
    for role, path in paths.items():
        _write_signed_evidence(
            path,
            role=role,
            signer=_Signer(purposes[role]),
            payload=payloads[role],
            issued_at=issued_at.isoformat().replace("+00:00", "Z"),
            expires_at=expires_at.isoformat().replace("+00:00", "Z"),
        )
    return paths


def _hardware_payload(*, real_hardware: bool) -> dict[str, object]:
    return {
        "real_hardware_evidence": real_hardware,
        "owner_approved_target": True,
        "simulator_substitution": False,
    }


def _write_signed_evidence(
    path: Path,
    *,
    role: str,
    signer: _Signer,
    payload: Mapping[str, object],
    tier: str = "production_p1r0",
    commit: str = _COMMIT,
    issued_at: str = "2026-08-27T11:55:00Z",
    expires_at: str = "2026-08-27T13:00:00Z",
) -> None:
    envelope: dict[str, object] = {
        "schema_version": "tuntun.acceptance-subordinate-evidence.v1",
        "role": role,
        "run_mode": "production",
        "evidence_tier": tier,
        "candidate": _candidate_binding().to_report() | {"commit": commit},
        "payload": dict(payload),
        "payload_sha256": sha256(canonical_mapping_bytes(payload)).hexdigest(),
        "issued_at": issued_at,
        "expires_at": expires_at,
        "signer_key_id": signer.key_id,
        "signing_purpose": signer.purpose,
    }
    envelope["signature"] = signer.sign(canonical_mapping_bytes(envelope))
    path.write_bytes(canonical_mapping_bytes(envelope))
