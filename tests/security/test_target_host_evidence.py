from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

import scripts.evidence as evidence
from scripts.collect_release_evidence import verify_target_receipts
from tests.security.task5_evidence_support import DIGEST_C, NOW, make_target_receipts, resign

REQUIRED_RUNTIME_FACTS = {"process_tree", "dns", "listeners", "sockets", "packet_egress"}
FAIL_CLOSED_REJECTION = (
    "target receipt binding|commissioned target identity|clock attestation|"
    "collection bracket|invalid evidence envelope or payload schema"
)


def _verify(receipts):
    return verify_target_receipts(
        receipts.candidate,
        receipts.receipts,
        receipts.requests,
        receipts.brackets,
        receipts.schemas,
        receipts.registry,
        receipts.commissioning,
        expected_config_sha256=receipts.runner.config_sha256(),
        verification_now=receipts.verification_now,
        verification_monotonic_ns=receipts.verification_monotonic_ns,
    )


def test_target_receipts_cover_runtime_and_both_network_vantages(tmp_path) -> None:
    receipts = make_target_receipts(tmp_path)

    result = _verify(receipts)

    assert set(result.runtime.fact_artifacts) == REQUIRED_RUNTIME_FACTS
    assert {result.lan_scan.vantage, result.outer_scan.vantage} == {"lan", "outer"}
    assert result.runtime.unexpected_endpoint_count == 0
    assert result.lan_scan.unexpected_open_ports == ()
    assert result.outer_scan.unexpected_open_ports == ()


@pytest.mark.parametrize(
    "changed",
    [
        "candidate_version",
        "commit",
        "installed_artifact_sha256",
        "target_host_id",
        "target_evidence_namespace",
        "target_evidence_key_id",
        "target_evidence_cert_fingerprint",
        "installed_manifest_sha256",
        "installed_core_leaf_fingerprint",
        "config_sha256",
        "boot_id",
        "observed_from",
        "observed_until",
        "fact_artifact_sha256",
    ],
)
def test_resigned_target_receipt_with_wrong_binding_is_rejected(tmp_path, changed) -> None:
    receipts = make_target_receipts(tmp_path)
    payload = dict(receipts.receipts["target_runtime"].payload)
    if changed == "fact_artifact_sha256":
        payload["fact_artifacts"] = {
            **payload["fact_artifacts"],
            "dns": {**payload["fact_artifacts"]["dns"], "sha256": "f" * 64},
        }
    elif changed in {"observed_from", "observed_until"}:
        payload[changed] = (NOW + timedelta(hours=1)).isoformat()
    else:
        payload[changed] = "wrong" if changed.endswith(("id", "namespace")) else "f" * 64
    mutated = {
        **receipts.receipts,
        "target_runtime": resign(
            receipts.receipts["target_runtime"], receipts.keys["target_runtime"], payload
        ),
    }

    with pytest.raises(ValueError, match=FAIL_CLOSED_REJECTION):
        verify_target_receipts(
            receipts.candidate,
            mutated,
            receipts.requests,
            receipts.brackets,
            receipts.schemas,
            receipts.registry,
            receipts.commissioning,
            DIGEST_C,
            receipts.verification_now,
            receipts.verification_monotonic_ns,
        )


@pytest.mark.parametrize(
    "changed",
    [
        "runtime_receipt_sha256",
        "boot_id",
        "commit",
        "installed_artifact_sha256",
        "installed_manifest_sha256",
        "installed_core_leaf_fingerprint",
        "target_evidence_namespace",
        "target_evidence_key_id",
        "target_evidence_cert_fingerprint",
        "config_sha256",
        "scan_target",
        "observed_from",
        "observed_until",
        "collection_request_id",
        "collection_nonce_b64",
        "request_bracket_commitment",
        "collection_request_sha256",
    ],
)
def test_resigned_scan_cannot_substitute_runtime_binding(tmp_path, changed) -> None:
    receipts = make_target_receipts(tmp_path)
    payload = dict(receipts.receipts["lan_scan"].payload)
    payload[changed] = "wrong" if changed.endswith(("id", "target")) else "f" * 64
    mutated = {
        **receipts.receipts,
        "lan_scan": resign(receipts.receipts["lan_scan"], receipts.keys["network_scan"], payload),
    }
    with pytest.raises(ValueError, match=f"{FAIL_CLOSED_REJECTION}|collection replay"):
        verify_target_receipts(
            receipts.candidate,
            mutated,
            receipts.requests,
            receipts.brackets,
            receipts.schemas,
            receipts.registry,
            receipts.commissioning,
            DIGEST_C,
            receipts.verification_now,
            receipts.verification_monotonic_ns,
        )


@pytest.mark.parametrize(
    "missing",
    ["process_tree", "dns", "listeners", "sockets", "packet_egress", "lan_scan", "outer_scan"],
)
def test_missing_target_fact_or_scan_blocks_release(tmp_path, missing) -> None:
    receipts = make_target_receipts(tmp_path)
    if missing in {"lan_scan", "outer_scan"}:
        mutated = {key: value for key, value in receipts.receipts.items() if key != missing}
    else:
        runtime = dict(receipts.receipts["target_runtime"].payload)
        runtime["fact_artifacts"] = {
            key: value for key, value in runtime["fact_artifacts"].items() if key != missing
        }
        mutated = {
            **receipts.receipts,
            "target_runtime": resign(
                receipts.receipts["target_runtime"], receipts.keys["target_runtime"], runtime
            ),
        }
    with pytest.raises(
        ValueError, match="target evidence incomplete|invalid evidence envelope or payload schema"
    ):
        verify_target_receipts(
            receipts.candidate,
            mutated,
            receipts.requests,
            receipts.brackets,
            receipts.schemas,
            receipts.registry,
            receipts.commissioning,
            DIGEST_C,
            receipts.verification_now,
            receipts.verification_monotonic_ns,
        )


def test_cross_consistent_receipts_for_uncommissioned_target_are_rejected(tmp_path) -> None:
    receipts = make_target_receipts(tmp_path)
    commissioning = dict(receipts.commissioning.payload)
    commissioning["target_host_id"] = "f" * 64
    commissioned = resign(
        receipts.commissioning, receipts.keys["target_commissioning"], commissioning
    )

    with pytest.raises(ValueError, match="commissioned target identity"):
        verify_target_receipts(
            receipts.candidate,
            receipts.receipts,
            receipts.requests,
            receipts.brackets,
            receipts.schemas,
            receipts.registry,
            commissioned,
            DIGEST_C,
            receipts.verification_now,
            receipts.verification_monotonic_ns,
        )


def test_target_or_scan_evidence_older_than_thirty_minutes_is_rejected(tmp_path) -> None:
    receipts = make_target_receipts(tmp_path)
    with pytest.raises(ValueError, match="target evidence age"):
        verify_target_receipts(
            receipts.candidate,
            receipts.receipts,
            receipts.requests,
            receipts.brackets,
            receipts.schemas,
            receipts.registry,
            receipts.commissioning,
            DIGEST_C,
            receipts.verification_now,
            receipts.brackets["outer_scan"].received_monotonic_ns + 31 * 60 * 1_000_000_000,
        )


@pytest.mark.parametrize("remote_skew_seconds", (-180, 180))
def test_attested_positive_or_negative_remote_wall_skew_does_not_define_order(
    tmp_path, remote_skew_seconds
) -> None:
    receipts = make_target_receipts(tmp_path)
    runtime = dict(receipts.receipts["target_runtime"].payload)
    runtime["clock_attestation"] = {
        **runtime["clock_attestation"],
        "offset_us": remote_skew_seconds * 1_000_000,
        "uncertainty_us": 250_000,
    }
    shifted = {
        **receipts.receipts,
        "target_runtime": resign(
            receipts.receipts["target_runtime"], receipts.keys["target_runtime"], runtime
        ),
    }
    new_runtime_sha = evidence.signed_envelope_sha256(shifted["target_runtime"])
    for role in ("lan_scan", "outer_scan"):
        scan = dict(receipts.receipts[role].payload)
        scan["runtime_receipt_sha256"] = new_runtime_sha
        shifted[role] = resign(receipts.receipts[role], receipts.keys["network_scan"], scan)
    brackets = {
        **receipts.brackets,
        "target_runtime": replace(
            receipts.brackets["target_runtime"],
            receipt_sha256=new_runtime_sha,
        ),
        "lan_scan": replace(
            receipts.brackets["lan_scan"],
            receipt_sha256=evidence.signed_envelope_sha256(shifted["lan_scan"]),
        ),
        "outer_scan": replace(
            receipts.brackets["outer_scan"],
            receipt_sha256=evidence.signed_envelope_sha256(shifted["outer_scan"]),
        ),
    }
    result = verify_target_receipts(
        receipts.candidate,
        shifted,
        receipts.requests,
        brackets,
        receipts.schemas,
        receipts.registry,
        receipts.commissioning,
        receipts.runner.config_sha256(),
        receipts.verification_now,
        receipts.verification_monotonic_ns,
    )
    assert result.runtime.clock_attestation["uncertainty_us"] == 250_000


def test_future_signed_receipt_header_cannot_bypass_verifier_now(tmp_path) -> None:
    receipts = make_target_receipts(tmp_path)
    runtime = dict(receipts.receipts["target_runtime"].payload)
    future = receipts.verification_now + timedelta(hours=1)
    shifted = {
        **receipts.receipts,
        "target_runtime": resign(
            receipts.receipts["target_runtime"],
            receipts.keys["target_runtime"],
            runtime,
            now=future,
        ),
    }
    new_runtime_sha = evidence.signed_envelope_sha256(shifted["target_runtime"])
    for role in ("lan_scan", "outer_scan"):
        scan = dict(receipts.receipts[role].payload)
        scan["runtime_receipt_sha256"] = new_runtime_sha
        shifted[role] = resign(receipts.receipts[role], receipts.keys["network_scan"], scan)
    brackets = {
        **receipts.brackets,
        "target_runtime": replace(
            receipts.brackets["target_runtime"],
            receipt_sha256=new_runtime_sha,
        ),
        "lan_scan": replace(
            receipts.brackets["lan_scan"],
            receipt_sha256=evidence.signed_envelope_sha256(shifted["lan_scan"]),
        ),
        "outer_scan": replace(
            receipts.brackets["outer_scan"],
            receipt_sha256=evidence.signed_envelope_sha256(shifted["outer_scan"]),
        ),
    }

    with pytest.raises(ValueError, match="evidence outside signer validity|clock attestation"):
        verify_target_receipts(
            receipts.candidate,
            shifted,
            receipts.requests,
            brackets,
            receipts.schemas,
            receipts.registry,
            receipts.commissioning,
            receipts.runner.config_sha256(),
            receipts.verification_now,
            receipts.verification_monotonic_ns,
        )


@pytest.mark.parametrize(
    "mutation",
    (
        "excessive_clock_uncertainty",
        "replayed_nonce",
        "replayed_request_id",
        "overlapping_brackets",
        "rtt_exceeded",
    ),
)
def test_clock_replay_and_orchestrator_bracket_failures_are_rejected(tmp_path, mutation) -> None:
    receipts = make_target_receipts(tmp_path)
    mutated_receipts = dict(receipts.receipts)
    mutated_requests = dict(receipts.requests)
    mutated_brackets = dict(receipts.brackets)
    if mutation == "excessive_clock_uncertainty":
        runtime = dict(receipts.receipts["target_runtime"].payload)
        runtime["clock_attestation"] = {**runtime["clock_attestation"], "uncertainty_us": 3_000_000}
        mutated_receipts["target_runtime"] = resign(
            receipts.receipts["target_runtime"], receipts.keys["target_runtime"], runtime
        )
    elif mutation == "replayed_nonce":
        payload = dict(receipts.requests["outer_scan"].payload)
        payload["nonce_b64"] = receipts.requests["lan_scan"].payload["nonce_b64"]
        mutated_requests["outer_scan"] = receipts.keys["collection_request"].signer.sign(payload)
    elif mutation == "replayed_request_id":
        payload = dict(receipts.requests["outer_scan"].payload)
        payload["request_id"] = receipts.requests["lan_scan"].payload["request_id"]
        mutated_requests["outer_scan"] = receipts.keys["collection_request"].signer.sign(payload)
    elif mutation == "overlapping_brackets":
        mutated_brackets["lan_scan"] = replace(
            mutated_brackets["lan_scan"],
            sent_monotonic_ns=mutated_brackets["target_runtime"].received_monotonic_ns - 1,
        )
    elif mutation == "rtt_exceeded":
        mutated_brackets["outer_scan"] = replace(
            mutated_brackets["outer_scan"],
            received_monotonic_ns=mutated_brackets["outer_scan"].sent_monotonic_ns + 31_000_000_000,
        )
    with pytest.raises(
        ValueError,
        match=(
            "clock attestation|collection replay|collection bracket|target evidence age|"
            "invalid evidence envelope or payload schema"
        ),
    ):
        verify_target_receipts(
            receipts.candidate,
            mutated_receipts,
            mutated_requests,
            mutated_brackets,
            receipts.schemas,
            receipts.registry,
            receipts.commissioning,
            DIGEST_C,
            receipts.verification_now,
            receipts.verification_monotonic_ns,
        )


def test_old_signed_request_and_receipt_cannot_be_given_fresh_brackets(tmp_path) -> None:
    receipts = make_target_receipts(tmp_path)
    brackets = {
        **receipts.brackets,
        "lan_scan": replace(
            receipts.brackets["lan_scan"],
            sent_monotonic_ns=receipts.brackets["lan_scan"].sent_monotonic_ns + 10_000_000,
        ),
    }
    with pytest.raises(ValueError, match="collection bracket"):
        verify_target_receipts(
            receipts.candidate,
            receipts.receipts,
            receipts.requests,
            brackets,
            receipts.schemas,
            receipts.registry,
            receipts.commissioning,
            DIGEST_C,
            receipts.verification_now,
            receipts.verification_monotonic_ns,
        )
