from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import jsonschema
import pytest
from cryptography.hazmat.primitives import serialization

import scripts.evidence as evidence
from scripts.run_soak import (
    SoakSample,
    _run_soak_for_test,
    build_soak_bundle,
    run_soak,
)
from tests.acceptance.test_soak_evidence import (
    COMMIT,
    NOW,
    VERSION,
    ReceiptVerifier,
    SignedKey,
    _schema,
    _sign_bundle,
    _sign_soak,
    _signed_key,
    _soak_payload,
)


def test_soak_schema_forbids_summary_booleans_and_raw_content() -> None:
    schema = _schema("soak-evidence-v1.schema.json")
    payload = _minimal_soak_payload()

    jsonschema.Draft202012Validator(schema).validate(payload)
    for forbidden in (
        {"passed": True},
        {"accepted_latency_deviation": True},
        {"signature_verified": True},
        {"transcript": "raw family content"},
    ):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.Draft202012Validator(schema).validate({**payload, **forbidden})


def test_latency_deviation_schema_requires_lowercase_release_notes_digest() -> None:
    schema = _schema("latency-deviation-v1.schema.json")
    payload = _minimal_latency_payload()

    jsonschema.Draft202012Validator(schema).validate(payload)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.Draft202012Validator(schema).validate(
            {**payload, "release_notes_sha256": "A" * 64}
        )


def test_run_soak_computes_metrics_from_injected_measurement_records() -> None:
    signer = _signed_key("soak-run-v1", "soak_run")
    installed_digest = "d" * 64
    utc_clock, monotonic_clock = _clocks("mixed_500_turns")
    samples = _samples(
        "mixed_500_turns",
        stop_privacy_ms_by_ordinal={499: 251},
        first_audio_ms_by_ordinal={499: 4_001},
    )
    evidence_envelope = _run_soak_for_test(
        "mixed_500_turns",
        VERSION,
        COMMIT,
        _MeasurementSource(samples, clocks=(utc_clock, monotonic_clock)),
        _InstalledState(installed_digest),
        signer.signer,
        utc_clock=utc_clock,
        monotonic_clock=monotonic_clock,
    )

    payload = evidence_envelope.payload
    assert payload["kind"] == "mixed_500_turns"
    assert payload["completed_turns"] == 500
    assert payload["sample_count"] == 500
    assert payload["stop_privacy_p95_ms"] == 250
    assert payload["first_audio_p95_ms"] == 1_500
    assert payload["installed_artifact_sha256"] == installed_digest
    assert "passed" not in payload
    assert "transcript" not in payload
    assert "signature_verified" not in payload


@pytest.mark.parametrize(
    ("case", "match"),
    (
        ("absent", "sample_count"),
        ("short", "sample_count"),
        ("duplicate_ordinal", "sample_sequence"),
        ("reverse", "sample_sequence"),
        ("stalled", "sample_time"),
    ),
)
def test_run_soak_fails_closed_on_absent_short_or_inconsistent_samples(
    case: str,
    match: str,
) -> None:
    signer = _signed_key("soak-run-v1", "soak_run")
    utc_clock, monotonic_clock = _clocks("mixed_500_turns")
    samples_by_case = {
        "absent": (),
        "short": _samples("mixed_500_turns", count=499),
        "duplicate_ordinal": _samples("mixed_500_turns", duplicate_ordinal=17),
        "reverse": _samples("mixed_500_turns", reverse=True),
        "stalled": _samples("mixed_500_turns", stalled_ordinal=22),
    }

    with pytest.raises(ValueError, match=match):
        _run_soak_for_test(
            "mixed_500_turns",
            VERSION,
            COMMIT,
            _MeasurementSource(samples_by_case[case], clocks=(utc_clock, monotonic_clock)),
            _InstalledState("d" * 64),
            signer.signer,
            utc_clock=utc_clock,
            monotonic_clock=monotonic_clock,
        )


def test_run_soak_rejects_instant_fabricated_8h_samples() -> None:
    signer = _signed_key("soak-run-v1", "soak_run")
    samples = _samples("representative_noise_8h", count=480)
    utc_clock, monotonic_clock = _clocks("representative_noise_8h", advance=False)

    with pytest.raises(ValueError, match="elapsed"):
        _run_soak_for_test(
            "representative_noise_8h",
            VERSION,
            COMMIT,
            _MeasurementSource(samples, clocks=(utc_clock, monotonic_clock), advance=False),
            _InstalledState("d" * 64),
            signer.signer,
            utc_clock=utc_clock,
            monotonic_clock=monotonic_clock,
        )


def test_run_soak_rejects_wall_monotonic_mismatch_and_wrong_installed_artifact() -> None:
    signer = _signed_key("soak-run-v1", "soak_run")
    samples = _samples("representative_noise_8h", count=480)
    utc_clock, monotonic_clock = _clocks(
        "representative_noise_8h",
        monotonic_elapsed_seconds=28_700,
    )

    with pytest.raises(ValueError, match="elapsed_mismatch"):
        _run_soak_for_test(
            "representative_noise_8h",
            VERSION,
            COMMIT,
            _MeasurementSource(samples, clocks=(utc_clock, monotonic_clock)),
            _InstalledState("d" * 64),
            signer.signer,
            utc_clock=utc_clock,
            monotonic_clock=monotonic_clock,
        )

    utc_clock, monotonic_clock = _clocks("representative_noise_8h")
    with pytest.raises(ValueError, match="installed_artifact"):
        _run_soak_for_test(
            "representative_noise_8h",
            VERSION,
            COMMIT,
            _MeasurementSource(samples, clocks=(utc_clock, monotonic_clock)),
            _InstalledState("d" * 64, expected_commit="b" * 40),
            signer.signer,
            utc_clock=utc_clock,
            monotonic_clock=monotonic_clock,
        )


def test_production_run_soak_does_not_accept_forged_clocks_or_samples() -> None:
    samples = _samples("representative_noise_8h", count=480)
    utc_clock, monotonic_clock = _clocks("representative_noise_8h")
    signer = _TripwireSigner()

    with pytest.raises(TypeError):
        run_soak(  # type: ignore[call-arg]
            "representative_noise_8h",
            VERSION,
            COMMIT,
            _MeasurementSource(samples, clocks=(utc_clock, monotonic_clock)),
            _InstalledState("d" * 64),
            signer,
            utc_clock=utc_clock,
            monotonic_clock=monotonic_clock,
        )
    assert signer.sign_attempts == 0


def test_build_soak_bundle_refuses_failed_verified_runs(
    valid_soak_envelopes: tuple[evidence.SignedEvidence, ...],
    keys: dict[str, SignedKey],
    soak_schema: dict[str, Any],
    signer_registry: evidence.SignerRegistry,
    receipt_verifier: object,
) -> None:
    broken = list(valid_soak_envelopes)
    broken[0] = keys["soak_run"].signer.sign({**broken[0].payload, "stop_privacy_p95_ms": 251})

    with pytest.raises(ValueError, match="soak verification failed"):
        build_soak_bundle(
            tuple(broken),
            (),
            keys["soak_bundle"].signer,
            soak_schema=soak_schema,
            registry=signer_registry,
            version=VERSION,
            commit=COMMIT,
            now=NOW,
            receipt_verifier=receipt_verifier,
        )


def test_run_soak_cli_rejects_caller_supplied_synthetic_measurements(tmp_path: Path) -> None:
    samples_path = tmp_path / "samples.json"
    output_path = tmp_path / "run.json"
    _write_json(samples_path, {"samples": []})

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.run_soak",
            "run",
            "--kind",
            "mixed_500_turns",
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--samples",
            str(samples_path),
            "--output",
            str(output_path),
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode != 0
    assert not output_path.exists()


def test_documented_run_soak_cli_accepts_ceremony_shape_and_fails_closed(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "soak-500.json"
    env = os.environ.copy()
    env.pop("TUNTUN_RELEASE_CEREMONY_CONFIG", None)

    result = subprocess.run(
        [
            sys.executable,
            "scripts/run_soak.py",
            "--kind",
            "mixed_500_turns",
            "--turns",
            "500",
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--signer-service",
            "tuntun.release.soak-run",
            "--output",
            str(output_path),
        ],
        cwd=Path.cwd(),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 2
    assert "usage:" not in result.stderr
    assert "configured" in result.stderr
    assert not output_path.exists()


def test_documented_run_soak_cli_uses_trusted_production_composition(
    tmp_path: Path,
    keys: Mapping[str, SignedKey],
) -> None:
    installed_digest = "d" * 64
    observation_path = _soak_observation_path(
        tmp_path,
        "mixed_500_turns",
        _samples("mixed_500_turns"),
    )
    installed_path = _installed_state_path(tmp_path, installed_digest)
    registry_path = _registry_for_keys(tmp_path, keys)
    config_path = _production_composition_config_for_keys(
        tmp_path,
        keys,
        registry_path=registry_path,
        observation_paths={"mixed_500_turns": observation_path},
        installed_state_path=installed_path,
    )
    output_path = tmp_path / "soak-500.json"
    env = os.environ.copy()
    env["TUNTUN_RELEASE_CEREMONY_CONFIG"] = str(config_path)

    result = subprocess.run(
        [
            sys.executable,
            "scripts/run_soak.py",
            "--kind",
            "mixed_500_turns",
            "--turns",
            "500",
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--signer-service",
            "tuntun.release.soak-run",
            "--output",
            str(output_path),
        ],
        cwd=Path.cwd(),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    envelope = evidence.SignedEvidence.model_validate_json(output_path.read_bytes(), strict=True)
    registry = evidence.SignerRegistry.load(
        Path("security/schemas/evidence-signers-v1.schema.json"),
        registry_path,
    )
    opened = evidence.open_signed_evidence(
        envelope,
        _schema("soak-evidence-v1.schema.json"),
        registry,
        "soak_run",
        envelope.protected.signed_at + timedelta(minutes=5),
    )
    assert opened["kind"] == "mixed_500_turns"
    assert opened["sample_count"] == 500
    assert opened["installed_artifact_sha256"] == installed_digest


def test_documented_run_soak_cli_rejects_unknown_secret_provider_kind(
    tmp_path: Path,
    keys: Mapping[str, SignedKey],
) -> None:
    observation_path = _soak_observation_path(
        tmp_path,
        "mixed_500_turns",
        _samples("mixed_500_turns"),
    )
    installed_path = _installed_state_path(tmp_path, "d" * 64)
    registry_path = _registry_for_keys(tmp_path, keys)
    config_path = _production_composition_config_for_keys(
        tmp_path,
        keys,
        registry_path=registry_path,
        observation_paths={"mixed_500_turns": observation_path},
        installed_state_path=installed_path,
    )
    raw_config = json.loads(config_path.read_text(encoding="utf-8"))
    raw_config["secret_provider"]["kind"] = "caller_controlled_test_provider"
    config_path.write_bytes(evidence.canonical(raw_config))
    output_path = tmp_path / "soak-500.json"
    env = os.environ.copy()
    env["TUNTUN_RELEASE_CEREMONY_CONFIG"] = str(config_path)

    result = subprocess.run(
        [
            sys.executable,
            "scripts/run_soak.py",
            "--kind",
            "mixed_500_turns",
            "--turns",
            "500",
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--signer-service",
            "tuntun.release.soak-run",
            "--output",
            str(output_path),
        ],
        cwd=Path.cwd(),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 2
    assert "secret provider" in result.stderr
    assert not output_path.exists()


def test_run_soak_cli_supports_file_verify_and_module_bundle_decisions(
    tmp_path: Path,
    keys: Mapping[str, SignedKey],
) -> None:
    installed_digest = "d" * 64
    run_paths: list[Path] = []
    runs: list[evidence.SignedEvidence] = []
    for kind in ("mixed_500_turns", "representative_noise_8h", "thermal_memory_8h"):
        utc_clock, monotonic_clock = _clocks(kind)
        envelope = _run_soak_for_test(
            kind,
            VERSION,
            COMMIT,
            _MeasurementSource(_samples(kind), clocks=(utc_clock, monotonic_clock)),
            _InstalledState(installed_digest),
            keys["soak_run"].signer,
            utc_clock=utc_clock,
            monotonic_clock=monotonic_clock,
        )
        runs.append(envelope)
        path = tmp_path / f"{kind}.json"
        path.write_bytes(evidence.canonical(envelope.model_dump(mode="json")))
        run_paths.append(path)
    bundle = _sign_bundle(keys["soak_bundle"], tuple(runs), ())
    bundle_path = tmp_path / "bundle.json"
    bundle_path.write_bytes(evidence.canonical(bundle.model_dump(mode="json")))
    registry_path = _registry_for_keys(tmp_path, keys)
    verify_output = tmp_path / "verify-decision.json"
    verify = subprocess.run(
        [
            sys.executable,
            "scripts/run_soak.py",
            "verify",
            "--run",
            str(run_paths[0]),
            "--run",
            str(run_paths[1]),
            "--run",
            str(run_paths[2]),
            "--schema",
            "evals/reports/soak-evidence-v1.schema.json",
            "--registry",
            str(registry_path),
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--output",
            str(verify_output),
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )
    assert verify.returncode == 0, verify.stderr
    assert json.loads(verify_output.read_text(encoding="utf-8")) == {
        "allowed": True,
        "failures": [],
    }

    bundle_output = tmp_path / "bundle-decision.json"
    bundled = subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.run_soak",
            "bundle",
            "--bundle",
            str(bundle_path),
            "--bundle-schema",
            "evals/reports/soak-bundle-v1.schema.json",
            "--run-schema",
            "evals/reports/soak-evidence-v1.schema.json",
            "--deviation-schema",
            "evals/reports/latency-deviation-v1.schema.json",
            "--registry",
            str(registry_path),
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--output",
            str(bundle_output),
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )
    assert bundled.returncode == 0, bundled.stderr
    assert json.loads(bundle_output.read_text(encoding="utf-8")) == {
        "allowed": True,
        "failures": [],
    }


def test_documented_verify_soak_bundle_cli_builds_signed_bundle(
    tmp_path: Path,
    keys: Mapping[str, SignedKey],
) -> None:
    run_paths: list[Path] = []
    runs: list[evidence.SignedEvidence] = []
    for kind in ("mixed_500_turns", "representative_noise_8h", "thermal_memory_8h"):
        envelope = _sign_soak(keys["soak_run"], _soak_payload(kind))
        path = tmp_path / f"{kind}.json"
        path.write_bytes(evidence.canonical(envelope.model_dump(mode="json")))
        run_paths.append(path)
        runs.append(envelope)
    registry_path = _registry_for_keys(tmp_path, keys)
    config_path = _production_composition_config_for_keys(
        tmp_path,
        keys,
        registry_path=registry_path,
    )
    output_path = tmp_path / "soak-bundle.json"
    latency_dir = tmp_path / "latency-deviations"

    env = os.environ.copy()
    env["TUNTUN_RELEASE_CEREMONY_CONFIG"] = str(config_path)
    result = subprocess.run(
        [
            sys.executable,
            "scripts/verify_soak_evidence.py",
            "bundle",
            "--run-schema",
            "evals/reports/soak-evidence-v1.schema.json",
            "--bundle-schema",
            "evals/reports/soak-bundle-v1.schema.json",
            "--latency-deviation-schema",
            "evals/reports/latency-deviation-v1.schema.json",
            "--signer-registry",
            str(registry_path),
            "--signer-registry-schema",
            "security/schemas/evidence-signers-v1.schema.json",
            "--version",
            VERSION,
            "--commit",
            COMMIT,
            "--latency-deviation-dir",
            str(latency_dir),
            "--bundle-signer-service",
            "tuntun.release.soak-bundle",
            "--bundle-output",
            str(output_path),
            str(run_paths[0]),
            str(run_paths[1]),
            str(run_paths[2]),
        ],
        cwd=Path.cwd(),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    bundle = evidence.SignedEvidence.model_validate_json(
        output_path.read_bytes(),
        strict=True,
    )
    assert bundle.protected.purpose == "soak_bundle"
    assert bundle.payload["run_sha256_by_kind"] == {
        str(run.payload["kind"]): evidence.signed_envelope_sha256(run) for run in runs
    }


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
        public_key = signed.private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        signers.append(
            {
                "key_id": signed.signer.key_id,
                "algorithm": "Ed25519",
                "public_key_b64": base64.b64encode(public_key).decode("ascii"),
                "key_role": "owner" if purpose == "latency_deviation" else "automation",
                "purposes": [purpose],
                "not_before": (NOW - timedelta(days=1)).isoformat(),
                "not_after": (NOW + timedelta(days=30)).isoformat(),
                "revoked_at": None,
                "keychain_service": f"tuntun.release.{purpose.replace('_', '-')}",
                "keychain_account": "ed25519-v1",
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
def receipt_verifier() -> ReceiptVerifier:
    return ReceiptVerifier()


@pytest.fixture
def valid_soak_envelopes(keys: Mapping[str, SignedKey]) -> tuple[evidence.SignedEvidence, ...]:
    return tuple(
        _sign_soak(keys["soak_run"], _soak_payload(kind))
        for kind in ("mixed_500_turns", "representative_noise_8h", "thermal_memory_8h")
    )


def _minimal_soak_payload() -> dict[str, Any]:
    return {
        "schema_version": "tuntun.soak-evidence.v1",
        "kind": "mixed_500_turns",
        "run_id": "00000000-0000-4000-8000-000000000001",
        "version": VERSION,
        "commit": COMMIT,
        "started_at": "2026-09-05T00:00:00+00:00",
        "ended_at": "2026-09-05T01:30:00+00:00",
        "monotonic_elapsed_seconds": 5_400,
        "completed_turns": 500,
        "sample_count": 500,
        "sample_chain_sha256": "a" * 64,
        "installed_artifact_sha256": "b" * 64,
        "stop_privacy_p95_ms": 250,
        "wake_ack_p95_ms": 500,
        "reconnect_p95_ms": 30_000,
        "first_audio_p50_ms": 1_500,
        "first_audio_p95_ms": 4_000,
        "language_follow_rate_micros": 950_000,
        "identity_false_reject_rate_micros": 50_000,
        "identity_false_personalization_count": 0,
        "false_wake_count": 0,
        "unbounded_resource_growth": False,
        "duplicate_effect_count": 0,
        "private_data_finding_count": 0,
        "safety_failure_count": 0,
    }


def _minimal_latency_payload() -> dict[str, Any]:
    return {
        "schema_version": "tuntun.latency-deviation.v1",
        "candidate_version": VERSION,
        "candidate_commit": COMMIT,
        "run_id": "00000000-0000-4000-8000-000000000001",
        "metric": "first_audio_p95_ms",
        "observed_ms": 4_001,
        "limit_ms": 4_000,
        "release_notes_sha256": "c" * 64,
        "approved_at": datetime(2026, 9, 5, 11, 59, tzinfo=UTC).isoformat(),
        "expires_at": datetime(2026, 9, 12, 12, 0, tzinfo=UTC).isoformat(),
        "auth_receipt_id": "00000000-0000-4000-8000-000000000002",
        "auth_binding": {
            "household_id": "00000000-0000-4000-8000-000000000003",
            "proposal_id": "00000000-0000-4000-8000-000000000004",
            "turn_id": "00000000-0000-4000-8000-000000000005",
            "idempotency_key": "00000000-0000-4000-8000-000000000006",
            "action_name": "release.latency.accept",
            "resource_type": "soak_run",
            "resource_id": "00000000-0000-4000-8000-000000000001",
            "parameter_commitment": {
                "algorithm": "HMAC-SHA-256",
                "key_id": "release.latency.accept.test-v1",
                "value_b64": "A" * 43 + "=",
            },
            "policy_version": "phase1-v1",
            "session_id": "00000000-0000-4000-8000-000000000007",
            "subject_id": "00000000-0000-4000-8000-000000000008",
        },
    }


class _InstalledState:
    def __init__(
        self,
        installed_artifact_sha256: str,
        *,
        expected_version: str = VERSION,
        expected_commit: str = COMMIT,
    ) -> None:
        self.installed_artifact_sha256 = installed_artifact_sha256
        self.expected_version = expected_version
        self.expected_commit = expected_commit

    def artifact_sha256(self, version: str, commit: str) -> str:
        if version != self.expected_version or commit != self.expected_commit:
            raise ValueError("installed_artifact")
        return self.installed_artifact_sha256


class _MeasurementSource:
    def __init__(
        self,
        samples: tuple[SoakSample, ...],
        *,
        clocks: tuple[_UtcClock, _MonotonicClock],
        advance: bool = True,
    ) -> None:
        self._samples = samples
        self._clocks = clocks
        self._advance = advance

    def collect(
        self,
        kind: str,
        version: str,
        commit: str,
        run_id: UUID,
    ) -> tuple[SoakSample, ...]:
        assert kind in {"mixed_500_turns", "representative_noise_8h", "thermal_memory_8h"}
        assert version == VERSION
        assert commit == COMMIT
        assert type(run_id) is UUID
        if self._advance:
            for clock in self._clocks:
                clock.advance_to_end()
        return self._samples


class _TripwireSigner:
    key_id = "tripwire-soak-run-v1"
    purpose = "soak_run"

    def __init__(self) -> None:
        self.sign_attempts = 0

    def sign(self, payload: Mapping[str, Any]) -> evidence.SignedEvidence:
        del payload
        self.sign_attempts += 1
        raise AssertionError("forged production samples reached signer")


class _UtcClock:
    def __init__(self, started: datetime, ended: datetime) -> None:
        self._current = started
        self._ended = ended

    def now(self) -> datetime:
        return self._current

    def advance_to_end(self) -> None:
        self._current = self._ended


class _MonotonicClock:
    def __init__(self, started_ns: int, ended_ns: int) -> None:
        self._current = started_ns
        self._ended = ended_ns

    def now_ns(self) -> int:
        return self._current

    def advance_to_end(self) -> None:
        self._current = self._ended


def _duration(kind: str) -> timedelta:
    return timedelta(hours=8) if kind.endswith("_8h") else timedelta(minutes=90)


def _clocks(
    kind: str,
    *,
    monotonic_elapsed_seconds: int | None = None,
    advance: bool = True,
) -> tuple[_UtcClock, _MonotonicClock]:
    duration = _duration(kind)
    started = NOW - duration
    ended = NOW if advance else started
    monotonic_elapsed = (
        monotonic_elapsed_seconds
        if monotonic_elapsed_seconds is not None
        else int(duration.total_seconds())
    )
    return _UtcClock(started, ended), _MonotonicClock(0, monotonic_elapsed * 1_000_000_000)


def _samples(
    kind: str,
    *,
    count: int | None = None,
    duplicate_ordinal: int | None = None,
    reverse: bool = False,
    stalled_ordinal: int | None = None,
    stop_privacy_ms_by_ordinal: Mapping[int, int] | None = None,
    first_audio_ms_by_ordinal: Mapping[int, int] | None = None,
) -> tuple[SoakSample, ...]:
    sample_count = count if count is not None else (480 if kind.endswith("_8h") else 500)
    started = NOW - _duration(kind)
    step = timedelta(minutes=1) if kind.endswith("_8h") else _duration(kind) / sample_count
    stop_overrides = dict(stop_privacy_ms_by_ordinal or {})
    audio_overrides = dict(first_audio_ms_by_ordinal or {})
    rows: list[SoakSample] = []
    for ordinal in range(sample_count):
        sample_started = started + ordinal * step
        sample_ended = sample_started + step
        monotonic_started = ordinal * int(step.total_seconds() * 1_000_000_000)
        monotonic_ended = (ordinal + 1) * int(step.total_seconds() * 1_000_000_000)
        if stalled_ordinal == ordinal:
            monotonic_ended = monotonic_started
        sample_ordinal = ordinal - 1 if duplicate_ordinal == ordinal else ordinal
        rows.append(
            SoakSample(
                ordinal=sample_ordinal,
                utc_started_at=sample_started,
                utc_ended_at=sample_ended,
                monotonic_started_ns=monotonic_started,
                monotonic_ended_ns=monotonic_ended,
                turn_completed=kind == "mixed_500_turns",
                stop_privacy_ms=stop_overrides.get(ordinal, 250),
                wake_ack_ms=500,
                reconnect_ms=30_000,
                first_audio_ms=audio_overrides.get(ordinal, 1_500),
                language_followed=True,
            )
        )
    if reverse:
        rows = list(reversed(rows))
    return tuple(rows)


def _write_json(path: Path, value: Mapping[str, Any]) -> None:
    path.write_text(json.dumps(value, sort_keys=True), encoding="utf-8")


def _registry_for_keys(tmp_path: Path, keys: Mapping[str, SignedKey]) -> Path:
    signers: list[dict[str, Any]] = []
    for purpose, signed in sorted(keys.items()):
        public_key = signed.private_key.public_key().public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        signers.append(
            {
                "key_id": signed.signer.key_id,
                "algorithm": "Ed25519",
                "public_key_b64": base64.b64encode(public_key).decode("ascii"),
                "key_role": "owner" if purpose == "latency_deviation" else "automation",
                "purposes": [purpose],
                "not_before": (NOW - timedelta(days=1)).isoformat(),
                "not_after": (NOW + timedelta(days=30)).isoformat(),
                "revoked_at": None,
                "keychain_service": f"tuntun.release.{purpose.replace('_', '-')}",
                "keychain_account": "ed25519-v1",
            }
        )
    registry_path = tmp_path / "evidence-signers-v1.json"
    registry_path.write_bytes(
        evidence.canonical(
            {
                "schema_version": "tuntun.evidence-signers.v1",
                "signers": signers,
            }
        )
    )
    return registry_path


def _production_composition_config_for_keys(
    tmp_path: Path,
    keys: Mapping[str, SignedKey],
    *,
    registry_path: Path,
    observation_paths: Mapping[str, Path] | None = None,
    installed_state_path: Path | None = None,
    database_path: Path | None = None,
    passkey_response_path: Path | None = None,
    household_id: UUID | None = None,
    subject_id: UUID | None = None,
    session_id: UUID | None = None,
) -> Path:
    secret_path = _secret_provider_config_for_keys(tmp_path, keys)
    value: dict[str, object] = {
        "schema_version": "tuntun.release-ceremony-composition.v1",
        "signer_registry": str(registry_path),
        "signer_registry_schema": str(
            Path("security/schemas/evidence-signers-v1.schema.json").resolve()
        ),
        "secret_provider": {"kind": "static_file", "path": str(secret_path)},
    }
    if observation_paths is not None:
        value["soak_measurements"] = {
            "kind": "file_observations",
            "paths_by_kind": {
                str(kind): str(path) for kind, path in sorted(observation_paths.items())
            },
        }
    if installed_state_path is not None:
        value["installed_state"] = {"kind": "file", "path": str(installed_state_path)}
    if database_path is not None:
        if (
            passkey_response_path is None
            or household_id is None
            or subject_id is None
            or session_id is None
        ):
            raise AssertionError("latency approval fixture is incomplete")
        value["latency_approval"] = {
            "kind": "local_passkey_sqlite",
            "database": {"kind": "sqlite", "path": str(database_path)},
            "household_id": str(household_id),
            "subject_id": str(subject_id),
            "session_id": str(session_id),
            "passkey_response_file": str(passkey_response_path),
            "expires_seconds": 604_800,
        }
    path = tmp_path / "release-ceremony-composition.json"
    path.write_bytes(evidence.canonical(value))
    return path


def _secret_provider_config_for_keys(tmp_path: Path, keys: Mapping[str, SignedKey]) -> Path:
    from tests.identity_support import task1_test_identity_keys

    secrets: list[dict[str, str]] = []
    for purpose, signed in sorted(keys.items()):
        private_seed = signed.private_key.private_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PrivateFormat.Raw,
            encryption_algorithm=serialization.NoEncryption(),
        )
        secrets.append(
            {
                "service": f"tuntun.release.{purpose.replace('_', '-')}",
                "account": "ed25519-v1",
                "value_b64": base64.b64encode(private_seed).decode("ascii"),
            }
        )
    task1_keys = task1_test_identity_keys()
    for service, root, key_id in (
        ("tuntun.identity.profile", task1_keys.profile.root_key, task1_keys.profile.key_id),
        ("tuntun.identity.receipts", task1_keys.receipt.root_key, task1_keys.receipt.key_id),
        (
            "tuntun.identity.action-parameters",
            task1_keys.action_parameters.root_key,
            task1_keys.action_parameters.key_id,
        ),
        (
            "tuntun.identity.audit-chain",
            task1_keys.audit_chain.root_key,
            task1_keys.audit_chain.key_id,
        ),
        (
            "tuntun.identity.audit-payload",
            task1_keys.audit_payload.root_key,
            task1_keys.audit_payload.key_id,
        ),
    ):
        secrets.append(
            {
                "service": service,
                "account": "root-v1",
                "value_b64": base64.b64encode(root).decode("ascii"),
            }
        )
        secrets.append(
            {
                "service": service,
                "account": "key-id-v1",
                "value_b64": base64.b64encode(key_id.encode("ascii")).decode("ascii"),
            }
        )
    path = tmp_path / "release-secret-provider.json"
    path.write_bytes(
        evidence.canonical(
            {
                "schema_version": "tuntun.release-secret-provider.v1",
                "secrets": secrets,
            }
        )
    )
    return path


def _soak_observation_path(
    tmp_path: Path,
    kind: str,
    samples: tuple[SoakSample, ...],
) -> Path:
    started = NOW - _duration(kind)
    path = tmp_path / f"{kind}-observations.json"
    path.write_bytes(
        evidence.canonical(
            {
                "schema_version": "tuntun.release-soak-observations.v1",
                "kind": kind,
                "version": VERSION,
                "commit": COMMIT,
                "wall_started_at": started,
                "wall_ended_at": NOW,
                "monotonic_started_ns": 0,
                "monotonic_ended_ns": int(_duration(kind).total_seconds()) * 1_000_000_000,
                "samples": [_sample_observation(sample) for sample in samples],
            }
        )
    )
    return path


def _sample_observation(sample: SoakSample) -> dict[str, object]:
    return {
        "duplicate_effect_count": sample.duplicate_effect_count,
        "false_wake": sample.false_wake,
        "first_audio_ms": sample.first_audio_ms,
        "identity_false_personalization": sample.identity_false_personalization,
        "identity_false_reject": sample.identity_false_reject,
        "language_followed": sample.language_followed,
        "monotonic_ended_ns": sample.monotonic_ended_ns,
        "monotonic_started_ns": sample.monotonic_started_ns,
        "ordinal": sample.ordinal,
        "private_data_finding_count": sample.private_data_finding_count,
        "reconnect_ms": sample.reconnect_ms,
        "safety_failure_count": sample.safety_failure_count,
        "stop_privacy_ms": sample.stop_privacy_ms,
        "turn_completed": sample.turn_completed,
        "unbounded_resource_growth": sample.unbounded_resource_growth,
        "utc_ended_at": sample.utc_ended_at,
        "utc_started_at": sample.utc_started_at,
        "wake_ack_ms": sample.wake_ack_ms,
    }


def _installed_state_path(tmp_path: Path, installed_digest: str) -> Path:
    path = tmp_path / "installed-state.json"
    path.write_bytes(
        evidence.canonical(
            {
                "schema_version": "tuntun.release-installed-state.v1",
                "version": VERSION,
                "commit": COMMIT,
                "installed_artifact_sha256": installed_digest,
            }
        )
    )
    return path
