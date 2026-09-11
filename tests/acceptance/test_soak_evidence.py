from __future__ import annotations

import base64
import dataclasses
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext

import scripts.evidence as evidence
from scripts.run_soak import build_soak_bundle
from scripts.verify_soak_evidence import verify_soak_bundle, verify_soaks

NOW = datetime(2026, 9, 5, 12, 0, tzinfo=UTC)
VERSION = "0.1.0-beta.1"
COMMIT = "a" * 40


class FixedClock:
    def __init__(self, value: datetime = NOW) -> None:
        self.value = value

    def now(self) -> datetime:
        return self.value


@dataclasses.dataclass(frozen=True, slots=True)
class SignedKey:
    private_key: Ed25519PrivateKey
    signer: evidence.EvidenceSigner


class ReceiptVerifier:
    def commitment(self, purpose: str, parameters: Mapping[str, Any]) -> Commitment:
        digest = sha256(evidence.canonical({"purpose": purpose, "parameters": dict(parameters)}))
        return Commitment(
            algorithm="HMAC-SHA-256",
            key_id=f"{purpose}.test-v1",
            value_b64=base64.b64encode(digest.digest()).decode("ascii"),
        )

    def verify_owner(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext:
        del approved_at
        return AuthContext(
            grant_id=receipt_id,
            subject_id=expected_binding.subject_id,
            binding=expected_binding,
            assurance=AssuranceLevel.PASSKEY_VERIFIED,
            assurance_source="passkey",
            consumed_at=NOW,
        )


def _public_key_b64(private_key: Ed25519PrivateKey) -> str:
    raw = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.Raw,
        format=serialization.PublicFormat.Raw,
    )
    return base64.b64encode(raw).decode("ascii")


def _signed_key(key_id: str, purpose: str) -> SignedKey:
    private_key = Ed25519PrivateKey.generate()
    return SignedKey(
        private_key, evidence.EvidenceSigner(key_id, purpose, private_key, FixedClock())
    )


@pytest.fixture
def keys() -> dict[str, SignedKey]:
    return {
        "soak_run": _signed_key("soak-run-v1", "soak_run"),
        "soak_bundle": _signed_key("soak-bundle-v1", "soak_bundle"),
        "latency_deviation": _signed_key("latency-deviation-owner-v1", "latency_deviation"),
    }


@pytest.fixture
def signer_registry(tmp_path: Path, keys: Mapping[str, SignedKey]) -> evidence.SignerRegistry:
    signers: list[dict[str, Any]] = []
    for purpose, signed in sorted(keys.items()):
        signers.append(
            {
                "key_id": signed.signer.key_id,
                "algorithm": "Ed25519",
                "public_key_b64": _public_key_b64(signed.private_key),
                "key_role": "owner" if purpose == "latency_deviation" else "automation",
                "purposes": [purpose],
                "not_before": (NOW - timedelta(days=1)).isoformat(),
                "not_after": (NOW + timedelta(days=30)).isoformat(),
                "revoked_at": None,
            }
        )
    registry_path = tmp_path / "evidence-signers-v1.json"
    registry_path.write_bytes(
        evidence.canonical({"schema_version": "tuntun.evidence-signers.v1", "signers": signers})
    )
    return evidence.SignerRegistry.load(
        Path("security/schemas/evidence-signers-v1.schema.json"),
        registry_path,
    )


@pytest.fixture
def soak_schema() -> dict[str, Any]:
    return _schema("soak-evidence-v1.schema.json")


@pytest.fixture
def bundle_schema() -> dict[str, Any]:
    return _schema("soak-bundle-v1.schema.json")


@pytest.fixture
def deviation_schema() -> dict[str, Any]:
    return _schema("latency-deviation-v1.schema.json")


@pytest.fixture
def receipt_verifier() -> ReceiptVerifier:
    return ReceiptVerifier()


@pytest.fixture
def no_latency_deviations() -> dict[str, evidence.SignedEvidence]:
    return {}


@pytest.fixture
def valid_soak_envelopes(keys: Mapping[str, SignedKey]) -> tuple[evidence.SignedEvidence, ...]:
    return tuple(
        _sign_soak(keys["soak_run"], _soak_payload(kind))
        for kind in ("mixed_500_turns", "representative_noise_8h", "thermal_memory_8h")
    )


@pytest.fixture
def valid_soak_bundle(
    valid_soak_envelopes: tuple[evidence.SignedEvidence, ...],
    keys: Mapping[str, SignedKey],
) -> evidence.SignedEvidence:
    return _sign_bundle(keys["soak_bundle"], tuple(valid_soak_envelopes), ())


@pytest.fixture
def valid_latency_case(
    valid_soak_envelopes: tuple[evidence.SignedEvidence, ...],
    keys: Mapping[str, SignedKey],
    receipt_verifier: ReceiptVerifier,
) -> tuple[tuple[evidence.SignedEvidence, ...], evidence.SignedEvidence]:
    runs = list(valid_soak_envelopes)
    runs[0] = _sign_soak(
        keys["soak_run"],
        {**runs[0].payload, "first_audio_p95_ms": 4_001},
    )
    deviation = _sign_deviation(keys["latency_deviation"], runs[0].payload, receipt_verifier)
    return tuple(runs), deviation


def test_nominal_label_cannot_replace_elapsed_time(
    valid_soak_envelopes: tuple[evidence.SignedEvidence, ...],
    keys: Mapping[str, SignedKey],
    soak_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    no_latency_deviations: Mapping[str, evidence.SignedEvidence],
    receipt_verifier: ReceiptVerifier,
) -> None:
    envelopes = list(valid_soak_envelopes)
    envelopes[1] = _sign_soak(
        keys["soak_run"],
        {**envelopes[1].payload, "monotonic_elapsed_seconds": 28_799},
    )

    decision = verify_soaks(
        tuple(envelopes),
        soak_schema,
        signer_registry,
        VERSION,
        COMMIT,
        NOW,
        no_latency_deviations,
        receipt_verifier,
    )

    assert not decision.allowed
    assert "representative_noise_8h:elapsed" in decision.failures


def test_exactly_three_unique_kinds_ids_and_commits_are_bound(
    valid_soak_envelopes: tuple[evidence.SignedEvidence, ...],
    keys: Mapping[str, SignedKey],
    soak_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    no_latency_deviations: Mapping[str, evidence.SignedEvidence],
    receipt_verifier: ReceiptVerifier,
) -> None:
    envelopes = list(valid_soak_envelopes)
    duplicate = str(envelopes[1].payload["run_id"])
    envelopes[2] = _sign_soak(
        keys["soak_run"],
        {**envelopes[2].payload, "commit": "b" * 40, "run_id": duplicate},
    )

    decision = verify_soaks(
        tuple(envelopes),
        soak_schema,
        signer_registry,
        VERSION,
        COMMIT,
        NOW,
        no_latency_deviations,
        receipt_verifier,
    )

    assert {"thermal_memory_8h:commit", "duplicate_run_id"} <= set(decision.failures)

    decision = verify_soaks(
        tuple(valid_soak_envelopes) + (valid_soak_envelopes[0],),
        soak_schema,
        signer_registry,
        VERSION,
        COMMIT,
        NOW,
        no_latency_deviations,
        receipt_verifier,
    )

    assert "run_count" in decision.failures
    assert "duplicate_kind" in decision.failures


def test_forged_verified_true_cannot_hide_payload_mutation(
    valid_soak_envelopes: tuple[evidence.SignedEvidence, ...],
    soak_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    no_latency_deviations: Mapping[str, evidence.SignedEvidence],
    receipt_verifier: ReceiptVerifier,
) -> None:
    envelope = valid_soak_envelopes[0]
    forged = envelope.model_copy(
        update={"payload": {**envelope.payload, "completed_turns": 1, "signature_verified": True}}
    )

    decision = verify_soaks(
        (forged, *valid_soak_envelopes[1:]),
        soak_schema,
        signer_registry,
        VERSION,
        COMMIT,
        NOW,
        no_latency_deviations,
        receipt_verifier,
    )

    assert not decision.allowed
    assert "envelope:0:invalid" in decision.failures


@pytest.mark.parametrize(
    ("index", "values", "reason"),
    (
        (0, {"stop_privacy_p95_ms": 251}, "mixed_500_turns:stop_privacy_p95_ms"),
        (0, {"language_follow_rate_micros": 949_999}, "mixed_500_turns:language_follow_rate"),
        (1, {"false_wake_count": 2}, "representative_noise_8h:false_wakes"),
        (2, {"unbounded_resource_growth": True}, "thermal_memory_8h:resource_growth"),
        (2, {"duplicate_effect_count": 1}, "thermal_memory_8h:duplicate_effects"),
        (
            0,
            {"identity_false_personalization_count": 1},
            "mixed_500_turns:false_personalization",
        ),
    ),
)
def test_signed_but_failing_thresholds_are_rejected(
    valid_soak_envelopes: tuple[evidence.SignedEvidence, ...],
    keys: Mapping[str, SignedKey],
    soak_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    no_latency_deviations: Mapping[str, evidence.SignedEvidence],
    receipt_verifier: ReceiptVerifier,
    index: int,
    values: Mapping[str, Any],
    reason: str,
) -> None:
    rows = list(valid_soak_envelopes)
    rows[index] = _sign_soak(keys["soak_run"], {**rows[index].payload, **values})

    decision = verify_soaks(
        tuple(rows),
        soak_schema,
        signer_registry,
        VERSION,
        COMMIT,
        NOW,
        no_latency_deviations,
        receipt_verifier,
    )

    assert not decision.allowed
    assert reason in decision.failures


def test_bundle_recomputes_complete_child_envelope_hashes(
    valid_soak_bundle: evidence.SignedEvidence,
    keys: Mapping[str, SignedKey],
    bundle_schema: dict[str, Any],
    soak_schema: dict[str, Any],
    deviation_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    receipt_verifier: ReceiptVerifier,
) -> None:
    forged = keys["soak_bundle"].signer.sign(
        {
            **valid_soak_bundle.payload,
            "run_sha256_by_kind": {
                "mixed_500_turns": "0" * 64,
                "representative_noise_8h": "1" * 64,
                "thermal_memory_8h": "2" * 64,
            },
        }
    )

    decision = verify_soak_bundle(
        forged,
        bundle_schema,
        soak_schema,
        deviation_schema,
        signer_registry,
        VERSION,
        COMMIT,
        NOW,
        receipt_verifier,
    )

    assert not decision.allowed
    assert "bundle_child_hashes" in decision.failures


def test_bundle_with_malformed_child_fails_closed_without_uncaught_exception(
    valid_soak_bundle: evidence.SignedEvidence,
    keys: Mapping[str, SignedKey],
    bundle_schema: dict[str, Any],
    soak_schema: dict[str, Any],
    deviation_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    receipt_verifier: ReceiptVerifier,
) -> None:
    malformed_child = {
        **valid_soak_bundle.payload["runs"][0],
        "payload": {"kind": "mixed_500_turns"},
    }
    forged = keys["soak_bundle"].signer.sign(
        {
            **valid_soak_bundle.payload,
            "runs": [malformed_child, *valid_soak_bundle.payload["runs"][1:]],
        }
    )

    decision = verify_soak_bundle(
        forged,
        bundle_schema,
        soak_schema,
        deviation_schema,
        signer_registry,
        VERSION,
        COMMIT,
        NOW,
        receipt_verifier,
    )

    assert not decision.allowed
    assert "bundle_runs" in decision.failures


def test_latency_boolean_cannot_replace_owner_signed_deviation(
    valid_soak_envelopes: tuple[evidence.SignedEvidence, ...],
    keys: Mapping[str, SignedKey],
    soak_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    no_latency_deviations: Mapping[str, evidence.SignedEvidence],
    receipt_verifier: ReceiptVerifier,
) -> None:
    rows = list(valid_soak_envelopes)
    rows[0] = _sign_soak(
        keys["soak_run"],
        {
            **rows[0].payload,
            "first_audio_p95_ms": 4_001,
            "accepted_latency_deviation": True,
        },
    )

    decision = verify_soaks(
        tuple(rows),
        soak_schema,
        signer_registry,
        VERSION,
        COMMIT,
        NOW,
        no_latency_deviations,
        receipt_verifier,
    )

    assert not decision.allowed
    assert "envelope:0:invalid" in decision.failures


def test_wall_and_monotonic_elapsed_must_match(
    valid_soak_envelopes: tuple[evidence.SignedEvidence, ...],
    keys: Mapping[str, SignedKey],
    soak_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    no_latency_deviations: Mapping[str, evidence.SignedEvidence],
    receipt_verifier: ReceiptVerifier,
) -> None:
    rows = list(valid_soak_envelopes)
    rows[1] = _sign_soak(
        keys["soak_run"],
        {**rows[1].payload, "monotonic_elapsed_seconds": 29_100},
    )

    decision = verify_soaks(
        tuple(rows),
        soak_schema,
        signer_registry,
        VERSION,
        COMMIT,
        NOW,
        no_latency_deviations,
        receipt_verifier,
    )

    assert not decision.allowed
    assert "representative_noise_8h:elapsed_mismatch" in decision.failures


def test_soak_runs_must_bind_same_installed_artifact(
    valid_soak_envelopes: tuple[evidence.SignedEvidence, ...],
    keys: Mapping[str, SignedKey],
    soak_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    no_latency_deviations: Mapping[str, evidence.SignedEvidence],
    receipt_verifier: ReceiptVerifier,
) -> None:
    rows = list(valid_soak_envelopes)
    rows[2] = _sign_soak(
        keys["soak_run"],
        {**rows[2].payload, "installed_artifact_sha256": "f" * 64},
    )

    decision = verify_soaks(
        tuple(rows),
        soak_schema,
        signer_registry,
        VERSION,
        COMMIT,
        NOW,
        no_latency_deviations,
        receipt_verifier,
    )

    assert not decision.allowed
    assert "installed_artifact_consistency" in decision.failures


def test_latency_receipt_cannot_be_reused_after_notes_or_expiry_change(
    valid_latency_case: tuple[tuple[evidence.SignedEvidence, ...], evidence.SignedEvidence],
    keys: Mapping[str, SignedKey],
    soak_schema: dict[str, Any],
    deviation_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    receipt_verifier: ReceiptVerifier,
) -> None:
    runs, deviation = valid_latency_case
    run_id = str(runs[0].payload["run_id"])
    other_digest = "f" * 64 if deviation.payload["release_notes_sha256"] != "f" * 64 else "e" * 64

    for mutation in (
        {"release_notes_sha256": other_digest},
        {"expires_at": (NOW + timedelta(minutes=1)).isoformat()},
    ):
        forged = keys["latency_deviation"].signer.sign({**deviation.payload, **mutation})
        decision = verify_soaks(
            runs,
            soak_schema,
            signer_registry,
            VERSION,
            COMMIT,
            NOW,
            {run_id: forged},
            receipt_verifier,
            deviation_schema,
        )
        assert not decision.allowed
        assert "mixed_500_turns:latency_deviation" in decision.failures


def test_latency_release_notes_digest_must_be_lowercase_hex(
    valid_latency_case: tuple[tuple[evidence.SignedEvidence, ...], evidence.SignedEvidence],
    keys: Mapping[str, SignedKey],
    soak_schema: dict[str, Any],
    deviation_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    receipt_verifier: ReceiptVerifier,
) -> None:
    runs, deviation = valid_latency_case
    run_id = str(runs[0].payload["run_id"])
    forged = keys["latency_deviation"].signer.sign(
        {**deviation.payload, "release_notes_sha256": "A" * 64}
    )

    decision = verify_soaks(
        runs,
        soak_schema,
        signer_registry,
        VERSION,
        COMMIT,
        NOW,
        {run_id: forged},
        receipt_verifier,
        deviation_schema,
    )

    assert not decision.allowed
    assert "mixed_500_turns:latency_deviation" in decision.failures


def test_build_soak_bundle_refuses_duplicate_latency_deviations(
    valid_latency_case: tuple[tuple[evidence.SignedEvidence, ...], evidence.SignedEvidence],
    keys: Mapping[str, SignedKey],
    soak_schema: dict[str, Any],
    deviation_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    receipt_verifier: ReceiptVerifier,
) -> None:
    runs, deviation = valid_latency_case

    with pytest.raises(ValueError, match="duplicate_latency_deviation"):
        build_soak_bundle(
            runs,
            (deviation, deviation),
            keys["soak_bundle"].signer,
            soak_schema=soak_schema,
            registry=signer_registry,
            version=VERSION,
            commit=COMMIT,
            now=NOW,
            receipt_verifier=receipt_verifier,
            deviation_schema=deviation_schema,
        )


def _schema(name: str) -> dict[str, Any]:
    value = evidence.parse_control_json(
        Path("evals/reports") / name,
        max_bytes=512 * 1024,
        require_canonical=False,
    )
    assert isinstance(value, dict)
    return value


def _soak_payload(kind: str) -> dict[str, Any]:
    started = NOW - timedelta(hours=9)
    ended = started + (timedelta(hours=8) if kind.endswith("_8h") else timedelta(minutes=90))
    return {
        "schema_version": "tuntun.soak-evidence.v1",
        "kind": kind,
        "run_id": str(uuid4()),
        "version": VERSION,
        "commit": COMMIT,
        "started_at": started.isoformat(),
        "ended_at": ended.isoformat(),
        "monotonic_elapsed_seconds": 28_800 if kind.endswith("_8h") else 5_400,
        "completed_turns": 500 if kind == "mixed_500_turns" else 0,
        "sample_count": 500,
        "sample_chain_sha256": sha256(f"{kind}:samples".encode()).hexdigest(),
        "installed_artifact_sha256": sha256(b"installed artifact").hexdigest(),
        "stop_privacy_p95_ms": 250,
        "wake_ack_p95_ms": 500,
        "reconnect_p95_ms": 30_000,
        "first_audio_p50_ms": 1_500,
        "first_audio_p95_ms": 4_000,
        "language_follow_rate_micros": 950_000,
        "identity_false_reject_rate_micros": 50_000,
        "identity_false_personalization_count": 0,
        "false_wake_count": 1 if kind == "representative_noise_8h" else 0,
        "unbounded_resource_growth": False,
        "duplicate_effect_count": 0,
        "private_data_finding_count": 0,
        "safety_failure_count": 0,
    }


def _sign_soak(signer: SignedKey, payload: Mapping[str, Any]) -> evidence.SignedEvidence:
    return signer.signer.sign(dict(payload))


def _sign_bundle(
    signer: SignedKey,
    runs: tuple[evidence.SignedEvidence, ...],
    deviations: tuple[evidence.SignedEvidence, ...],
) -> evidence.SignedEvidence:
    return signer.signer.sign(
        {
            "schema_version": "tuntun.soak-bundle.v1",
            "candidate_version": VERSION,
            "candidate_commit": COMMIT,
            "runs": [run.model_dump(mode="json") for run in runs],
            "latency_deviations": [item.model_dump(mode="json") for item in deviations],
            "run_sha256_by_kind": {
                str(run.payload["kind"]): evidence.signed_envelope_sha256(run) for run in runs
            },
            "latency_deviation_sha256_by_run": {
                str(item.payload["run_id"]): evidence.signed_envelope_sha256(item)
                for item in deviations
            },
        }
    )


def _sign_deviation(
    signer: SignedKey,
    run: Mapping[str, Any],
    receipt_verifier: ReceiptVerifier,
) -> evidence.SignedEvidence:
    expires_at = NOW + timedelta(days=7)
    approved_at = NOW - timedelta(minutes=1)
    payload = {
        "schema_version": "tuntun.latency-deviation.v1",
        "candidate_version": VERSION,
        "candidate_commit": COMMIT,
        "run_id": run["run_id"],
        "metric": "first_audio_p95_ms",
        "observed_ms": run["first_audio_p95_ms"],
        "limit_ms": 4_000,
        "release_notes_sha256": sha256(b"release notes").hexdigest(),
        "approved_at": approved_at.isoformat(),
        "expires_at": expires_at.isoformat(),
        "auth_receipt_id": str(uuid4()),
    }
    payload["auth_binding"] = _latency_binding(payload, receipt_verifier).model_dump(mode="json")
    return signer.signer.sign(payload)


def _latency_binding(
    payload: Mapping[str, Any],
    receipt_verifier: ReceiptVerifier,
) -> ActionBinding:
    proposal_id = uuid4()
    turn_id = uuid4()
    idempotency_key = uuid4()
    household_id = uuid4()
    session_id = uuid4()
    subject_id = uuid4()
    parameters = {
        "candidate_version": payload["candidate_version"],
        "candidate_commit": payload["candidate_commit"],
        "run_id": payload["run_id"],
        "metric": payload["metric"],
        "observed_ms": payload["observed_ms"],
        "limit_ms": payload["limit_ms"],
        "release_notes_sha256": payload["release_notes_sha256"],
        "expires_at": payload["expires_at"],
    }
    return ActionBinding(
        household_id=household_id,
        proposal_id=proposal_id,
        turn_id=turn_id,
        idempotency_key=idempotency_key,
        action_name="release.latency.accept",
        resource_type="soak_run",
        resource_id=UUID(str(payload["run_id"])),
        parameter_commitment=receipt_verifier.commitment("release.latency.accept", parameters),
        policy_version="phase1-v1",
        session_id=session_id,
        subject_id=subject_id,
    )
